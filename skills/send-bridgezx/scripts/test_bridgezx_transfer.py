#!/usr/bin/env python3
from __future__ import annotations

import argparse
import importlib.util
import io
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch


SCRIPT = Path(__file__).with_name("bridgezx_transfer.py")
SPEC = importlib.util.spec_from_file_location("bridgezx_transfer", SCRIPT)
assert SPEC and SPEC.loader
MODULE = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = MODULE
SPEC.loader.exec_module(MODULE)


class Result:
    def __init__(
        self,
        *,
        ok: bool = True,
        message: str = "sent",
        outcome_unknown: bool = False,
    ) -> None:
        self.ok = ok
        self.message = message
        self.outcome_unknown = outcome_unknown


class Probe:
    def __init__(
        self,
        status: str = "ready",
        target: str = "next",
        message: str = "Ready",
        version: str = "1.1.2",
    ) -> None:
        self.status = status
        self.target = target
        self.message = message
        self.version = version


def arguments(sources: list[str], **overrides: object) -> argparse.Namespace:
    values: dict[str, object] = {
        "sources": sources,
        "client_root": None,
        "ip": None,
        "port": None,
        "target": None,
        "destination": None,
        "ordered": False,
        "quiet": True,
        "device": None,
        "devices": False,
        "forget": None,
    }
    values.update(overrides)
    return argparse.Namespace(**values)


MAC_A, MAC_B = "02:00:00:00:00:0a", "02:00:00:00:00:0b"


def registry() -> dict[str, object]:
    return {
        "last_ip": "192.0.2.99",
        "devices": {
            "classic": {
                "ip": "192.0.2.10",
                "mac": MAC_A,
                "target": "classic",
                "seen": "2026-01-01",
            },
            "next": {
                "ip": "192.0.2.20",
                "mac": MAC_B,
                "target": "next",
                "seen": "2026-01-02",
            },
        },
    }


def fake_api(**overrides: object) -> MODULE.BridgeZXAPI:
    values: dict[str, object] = {
        "default_port": 6144,
        "ready_status": "ready",
        "load_config": Mock(
            return_value={"last_ip": "192.0.2.10", "ip_history": ["192.0.2.9"]}
        ),
        "save_config": Mock(),
        "neighbours": Mock(return_value={}),
        "remember_ip": Mock(),
        "probe": Mock(return_value=Probe()),
        "send_queue": Mock(return_value=Result()),
        "build_remote_path_map": Mock(return_value=[]),
        "progress": Mock(),
        "finish_progress": Mock(),
    }
    values.update(overrides)
    return MODULE.BridgeZXAPI(**values)


class BridgeZXTransferTest(unittest.TestCase):
    def test_blank_arguments_do_not_select_cwd_or_a_remembered_machine(self):
        for values in ([""], ["--ip", "  ", str(SCRIPT)], ["--device", "", str(SCRIPT)]):
            with self.subTest(values=values):
                api = fake_api()
                with self.assertRaises(MODULE.UsageError):
                    MODULE.run(MODULE._parser().parse_args(values), api)
                api.build_remote_path_map.assert_not_called()
                api.probe.assert_not_called()
                api.send_queue.assert_not_called()

    def test_last_ip_destination_and_detected_target_reach_one_queue(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            first = Path(tmp) / "one.tap"
            second = Path(tmp) / "two.tap"
            first.write_bytes(b"1")
            second.write_bytes(b"2")
            api = fake_api()

            with patch("sys.stdout", new_callable=io.StringIO):
                code = MODULE.run(
                    arguments([str(first), str(second)], destination="GAMES/ARCADE"),
                    api,
                )

        self.assertEqual(code, 0)
        api.probe.assert_called_once_with("192.0.2.10", port=6144)
        api.remember_ip.assert_called_once_with("192.0.2.10")
        sent = api.send_queue.call_args
        self.assertEqual(sent.args[0], "192.0.2.10")
        self.assertEqual(sent.args[1], [str(first.resolve()), str(second.resolve())])
        self.assertEqual(sent.kwargs["destination"], "GAMES/ARCADE")
        self.assertEqual(sent.kwargs["target"], "next")
        self.assertEqual(sent.kwargs["expected_target"], "next")

    def test_explicit_ip_wins_and_ordered_sends_stop_on_failure(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            sources = [
                Path(tmp) / name for name in ("first.tap", "second.tap", "third.tap")
            ]
            for source in sources:
                source.write_bytes(b"x")
            send = Mock(
                side_effect=(
                    Result(message="first sent"),
                    Result(ok=False, message="second failed"),
                )
            )
            api = fake_api(send_queue=send)

            with (
                patch("sys.stdout", new_callable=io.StringIO),
                patch("sys.stderr", new_callable=io.StringIO) as errors,
            ):
                code = MODULE.run(
                    arguments(
                        [str(path) for path in sources],
                        ip="192.0.2.44",
                        ordered=True,
                    ),
                    api,
                )

        self.assertEqual(code, MODULE.EXIT_ERROR)
        self.assertEqual(send.call_count, 2)
        self.assertEqual(
            [entry.args[1] for entry in send.call_args_list],
            [[str(sources[0].resolve())], [str(sources[1].resolve())]],
        )
        self.assertIn("stopped after 1 of 3", errors.getvalue())

    def test_requested_target_mismatch_blocks_all_network_writes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "game.nex"
            source.write_bytes(b"nex")
            api = fake_api()

            with patch("sys.stderr", new_callable=io.StringIO) as errors:
                code = MODULE.run(arguments([str(source)], target="classic"), api)

        self.assertEqual(code, MODULE.EXIT_ERROR)
        api.send_queue.assert_not_called()
        api.remember_ip.assert_not_called()
        self.assertIn("requested classic", errors.getvalue())
        self.assertIn("detected next", errors.getvalue())

    def test_uncertain_result_is_not_retried(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "game.tap"
            source.write_bytes(b"tap")
            send = Mock(
                return_value=Result(
                    ok=False,
                    message="remote acknowledgement lost",
                    outcome_unknown=True,
                )
            )
            api = fake_api(send_queue=send)

            with (
                patch("sys.stdout", new_callable=io.StringIO),
                patch("sys.stderr", new_callable=io.StringIO) as errors,
            ):
                code = MODULE.run(arguments([str(source)]), api)

        self.assertEqual(code, MODULE.EXIT_UNCERTAIN)
        send.assert_called_once()
        self.assertIn("uncertain", errors.getvalue())

    def test_all_sources_are_planned_before_probe(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "bad.tap"
            source.write_bytes(b"tap")
            events: list[str] = []
            planner = Mock(side_effect=lambda _paths: events.append("plan"))

            def probe(*_args: object, **_kwargs: object) -> Probe:
                events.append("probe")
                return Probe()

            api = fake_api(build_remote_path_map=planner, probe=Mock(side_effect=probe))

            with patch("sys.stdout", new_callable=io.StringIO):
                code = MODULE.run(arguments([str(source)]), api)

        self.assertEqual(code, 0)
        self.assertEqual(events, ["plan", "probe"])

    def test_interrupted_preparation_stops_before_probe(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "game.tap"
            source.write_bytes(b"tap")
            api = fake_api(build_remote_path_map=Mock(side_effect=KeyboardInterrupt))

            with patch("sys.stderr", new_callable=io.StringIO) as errors:
                code = MODULE.run(arguments([str(source)]), api)

        self.assertEqual(code, MODULE.EXIT_INTERRUPTED)
        api.probe.assert_not_called()
        api.send_queue.assert_not_called()
        self.assertIn("preparation cancelled", errors.getvalue())

    def test_missing_history_is_a_usage_error(self) -> None:
        api = fake_api(load_config=Mock(return_value={}))
        with self.assertRaisesRegex(MODULE.UsageError, "no IP"):
            MODULE._selected_ip(None, api)


class DeviceRegistryTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.source = Path(self.tmp.name) / "game.tap"
        self.source.write_bytes(b"tap")

    def run_with(
        self,
        *,
        table: dict[str, str] | None = None,
        probe: Probe | None = None,
        config: dict[str, object] | None = None,
        sources: bool = True,
        **options: object,
    ) -> tuple[int, MODULE.BridgeZXAPI, str, str]:
        api = fake_api(
            load_config=Mock(return_value=registry() if config is None else config),
            neighbours=Mock(return_value=table or {}),
            probe=Mock(return_value=probe or Probe()),
        )
        with (
            patch("sys.stdout", new_callable=io.StringIO) as out,
            patch("sys.stderr", new_callable=io.StringIO) as err,
        ):
            code = MODULE.run(
                arguments([str(self.source)] if sources else [], **options), api
            )
        return code, api, out.getvalue(), err.getvalue()

    def saved(self, api: MODULE.BridgeZXAPI) -> dict[str, dict[str, object]]:
        return api.save_config.call_args.args[0]["devices"]

    def test_no_selector_fails_closed_instead_of_using_last_ip(self) -> None:
        lone = {"devices": {"classic": registry()["devices"]["classic"]}}
        for config, text in (
            (registry(), "classic, next"),
            ({**lone, "last_ip": "192.0.2.99"}, "192.0.2.99"),
        ):
            with self.assertRaisesRegex(MODULE.UsageError, text):
                self.run_with(config=config)
        for config in (lone, {**lone, "last_ip": "192.0.2.10"}):
            code, api, _out, _err = self.run_with(
                config=config,
                table={"192.0.2.10": MAC_A},
                probe=Probe(target="classic"),
            )
            self.assertEqual(code, 0)
            api.probe.assert_called_once_with("192.0.2.10", port=6144)
        for options in ({"device": "missing"}, {"device": "Bad Name"}):
            with self.assertRaises(MODULE.UsageError):
                self.run_with(**options)

    def test_named_device_uses_its_ip_and_refreshes_the_registry(self) -> None:
        code, api, out, _err = self.run_with(table={"192.0.2.20": MAC_B}, device="Next")

        self.assertEqual(code, 0)
        api.probe.assert_called_once_with("192.0.2.20", port=6144)
        self.assertIn("device 'next'", out)
        entry = self.saved(api)["next"]
        self.assertEqual((entry["ip"], entry["mac"]), ("192.0.2.20", MAC_B))
        self.assertNotEqual(entry["seen"], "2026-01-02")

    def test_bare_ip_is_identified_by_mac_and_releases_previous_owner(self) -> None:
        code, api, _out, _err = self.run_with(
            table={"192.0.2.77": MAC_B}, ip="192.0.2.77"
        )
        self.assertEqual(code, 0)
        self.assertEqual(self.saved(api)["next"]["ip"], "192.0.2.77")

        code, api, _out, _err = self.run_with(
            table={"192.0.2.10": MAC_B}, ip="192.0.2.10"
        )
        self.assertEqual(code, 0)
        devices = self.saved(api)
        self.assertEqual(devices["next"]["ip"], "192.0.2.10")
        self.assertEqual(devices["classic"]["ip"], "")
        self.assertEqual(devices["classic"]["mac"], MAC_A)

    def test_new_name_registers_only_after_ready_and_unknown_ip_stays_unnamed(
        self,
    ) -> None:
        other = "02:00:00:00:00:0c"
        code, api, _out, _err = self.run_with(
            table={"192.0.2.30": other}, device="uno", ip="192.0.2.30"
        )
        self.assertEqual(code, 0)
        self.assertEqual(self.saved(api)["uno"]["mac"], other)

        code, api, _out, err = self.run_with(
            table={"192.0.2.30": other}, ip="192.0.2.30"
        )
        self.assertEqual(code, 0)
        api.save_config.assert_not_called()
        self.assertIn("not a registered device", err)

        code, api, _out, _err = self.run_with(
            probe=Probe(status="not_running"), device="uno", ip="192.0.2.30"
        )
        self.assertEqual(code, MODULE.EXIT_ERROR)
        api.save_config.assert_not_called()

    def test_wrong_machine_blocks_send_and_registry_writes(self) -> None:
        cases = (
            ({"192.0.2.10": MAC_B}, "next", {"device": "classic"}),
            ({"192.0.2.10": "02:00:00:00:00:0c"}, "classic", {"device": "classic"}),
            ({"192.0.2.20": MAC_B}, "next", {"device": "classic", "ip": "192.0.2.20"}),
            ({}, "next", {"device": "classic"}),
        )
        for table, target, options in cases:
            with self.subTest(table=table, options=options):
                code, api, _out, err = self.run_with(
                    table=table, probe=Probe(target=target), **options
                )
                self.assertEqual(code, MODULE.EXIT_WRONG_MACHINE)
                self.assertIn("nothing sent", err)
                api.send_queue.assert_not_called()
                api.save_config.assert_not_called()
                api.remember_ip.assert_not_called()

    def test_remembered_named_ip_needs_identity_even_for_same_target(self) -> None:
        for options in ({"device": "next"}, {}):
            with self.subTest(options=options):
                config = {"devices": {"next": registry()["devices"]["next"]}}
                code, api, _, err = self.run_with(config=config, **options)
                self.assertEqual(code, MODULE.EXIT_WRONG_MACHINE)
                self.assertIn("--ip", err)
                api.send_queue.assert_not_called()
                api.save_config.assert_not_called()
                api.remember_ip.assert_not_called()
        code, api, _, _ = self.run_with(device="next", ip="192.0.2.20")
        self.assertEqual(code, 0)
        api.send_queue.assert_called_once()

    def test_silent_stale_ip_reports_where_the_mac_went_without_probing_it(
        self,
    ) -> None:
        code, api, _out, err = self.run_with(
            table={"192.0.2.55": MAC_A},
            probe=Probe(status="not_running", target=""),
            device="classic",
        )
        self.assertEqual(code, MODULE.EXIT_ERROR)
        api.probe.assert_called_once_with("192.0.2.10", port=6144)
        self.assertIn("--device classic --ip 192.0.2.55", err)
        self.assertIn("2026-01-01", err)

        code, _api, _out, err = self.run_with(
            table={"192.0.2.10": MAC_B},
            probe=Probe(status="not_running", target=""),
            device="classic",
        )
        self.assertEqual(code, MODULE.EXIT_ERROR)
        self.assertIn("another host", err)

    def test_registry_save_failure_does_not_block_a_verified_send(self) -> None:
        api = fake_api(
            load_config=Mock(return_value=registry()),
            neighbours=Mock(return_value={"192.0.2.20": MAC_B}),
            save_config=Mock(side_effect=OSError("read-only config")),
        )
        with (
            patch("sys.stdout", new_callable=io.StringIO),
            patch("sys.stderr", new_callable=io.StringIO) as err,
        ):
            code = MODULE.run(arguments([str(self.source)], device="next"), api)

        self.assertEqual(code, 0)
        api.send_queue.assert_called_once()
        self.assertIn("was not saved", err.getvalue())

    def test_listing_and_forgetting_need_no_sources_or_network(self) -> None:
        with patch("sys.stderr", new_callable=io.StringIO), self.assertRaises(SystemExit) as exc:
            MODULE._parser().parse_args(["--devices", "--forget", "next"])
        self.assertEqual(exc.exception.code, MODULE.EXIT_USAGE)

        code, api, out, _err = self.run_with(sources=False, devices=True)
        self.assertEqual(code, 0)
        self.assertIn("classic: ip=192.0.2.10 target=classic", out)
        self.assertIn(MAC_B, out)
        api.probe.assert_not_called()

        code, api, _out, _err = self.run_with(sources=False, forget="next")
        self.assertEqual(code, 0)
        self.assertNotIn("next", self.saved(api))

        for options in (
            {"sources": False, "forget": "missing"},
            {"sources": False},
            {"devices": True},
        ):
            with self.assertRaises(MODULE.UsageError):
                self.run_with(**options)

    def test_neighbour_cache_parses_localized_layouts(self) -> None:
        layouts = (
            (
                "nt",
                "Interfaz: 192.0.2.1 --- 0x7\n"
                "  Dirección de Internet   Dirección física   Tipo\n"
                "  192.0.2.10   02-00-00-00-00-0A   dinámico\n"
                "  192.0.2.255   ff-ff-ff-ff-ff-ff   estático\n",
            ),
            (
                "posix",
                "? (192.0.2.10) at 2:0:0:0:0:a on en0 ifscope [ethernet]\n"
                "? (192.0.2.11) at (incomplete) on en0\n",
            ),
            (
                "posix",
                "192.0.2.10 dev eth0 lladdr 02:00:00:00:00:0a REACHABLE\n"
                "192.0.2.11 dev eth0 FAILED\n",
            ),
        )
        for system, text in layouts:
            with (
                self.subTest(text=text),
                patch.object(MODULE.os, "name", system),
                patch.object(MODULE.subprocess, "run", return_value=Mock(stdout=text)),
            ):
                self.assertEqual(MODULE._arp_table(), {"192.0.2.10": MAC_A})
        with patch.object(
            MODULE.subprocess, "run", side_effect=FileNotFoundError("arp")
        ):
            self.assertEqual(MODULE._arp_table(), {})


if __name__ == "__main__":
    unittest.main()
