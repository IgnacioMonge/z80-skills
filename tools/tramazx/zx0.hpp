// TramaZX forward encoder. Classic and v2 use standard ZX0 readers.
#pragma once

#include <algorithm>
#include <array>
#include <cstdint>
#include <stdexcept>
#include <string>
#include <vector>

namespace tramazx {
using Bytes = std::vector<uint8_t>;
using Cost = int64_t;
struct Format {
    bool v2 = false;
    int eof = 256;
    bool shortReader = false;
    int highCode(int high) const { return high + (high >= eof); }
    int window() const { return (eof == 256 ? 255 : 254) * 128; }
    int shortWindow() const { return (eof - 1) * 128; }
};
constexpr Cost infinity = Cost{1} << 58;
// One unit = two bits. The low 16 bits break ties by number of commands.
constexpr Cost unit = 65536;
constexpr Cost byte = 4 * unit;

struct Choice {
    Cost cost = infinity;
    int pos = 0;

    void consider(Cost candidate, int at) {
        if (candidate < cost) *this = {candidate, at};
    }
};

// For literals from i to t, minimize 4*(t-i) + bit_width(t-i) + suffix[t].
// As t decreases, a cheaper base also has a shorter gap at every future query.
struct Targets {
    std::vector<Choice> points;

    void add(int t, Cost suffix) {
        Cost base = byte * t + suffix;
        while (!points.empty() && base <= points.back().cost) points.pop_back();
        // A 16-bit gap can never recover a difference of 16 units.
        if (!points.empty() && base >= points.front().cost + 16 * unit) return;
        points.push_back({base, t});
    }

    Choice after(int i, const std::vector<Cost>& gamma) const {
        Choice best;
        for (auto p : points) {
            if (p.cost >= best.cost) break;
            best.consider(p.cost + gamma[p.pos - i], p.pos);
        }
        if (best.pos) best.cost += 1 - byte * i;
        return best;
    }
};

struct Run {
    int end = 0;
    Choice tail;  // literals and another repeat at this distance
    Targets repeats;
};

struct Copy {
    int end = 0, distance = 1, repeat = 0;
};

struct ShortReaderError : std::runtime_error {
    explicit ShortReaderError(const std::string& why) : std::runtime_error(
        "stream requires the full Compact reader (" + why + ", omit --short and TRAMAZX_SHORT)") {}
};

struct Writer {
    Bytes data;
    Format format;
    int control = 0, mask = 0, peak = 0;

    void bit(bool value) {
        if (!mask) {
            control = int(data.size());
            data.push_back(0);
            mask = 128;
        }
        if (value) data[control] |= mask;
        mask >>= 1;
    }

    void elias(int value, bool high = false, bool backtrack = false) {
        // A remapped distance is above the marker. Only EOF may equal it.
        if (format.shortReader && (value > 255 || (high && value > format.eof)))
            throw ShortReaderError(high ? "distance exceeds " + std::to_string(format.shortWindow())
                                        : "Elias value exceeds 255");
        int top = 1;
        while (top * 2 <= value) top *= 2;
        for (int b = top / 2; b; b >>= 1) {
            if (!backtrack) bit(false);
            backtrack = false;
            bit(bool(value & b) != (high && format.v2));
        }
        if (!backtrack) bit(true);
    }

    void consumed(int end) {
        peak = std::max(peak, end - int(data.size()));
    }

    void literals(const Bytes& src, int i, int end) {
        if (!data.empty()) bit(false);
        elias(end - i);
        data.insert(data.end(), src.begin() + i, src.begin() + end);
        consumed(end);
    }

    void copy(int distance, int i, int end) {
        bit(distance != 0);
        if (distance) {
            int high = (distance + 127) / 128;
            elias(format.highCode(high), true);
            // The first length bit shares the low offset byte.
            data.push_back(uint8_t(2 * (128 * high - distance) + (end - i == 2)));
            elias(end - i - 1, false, true);
        } else {
            elias(end - i);
        }
        consumed(end);
    }
};

struct Parser {
    const Bytes& src;
    int n, start;
    Format format;
    std::vector<Cost> gamma;
    std::vector<Choice> best; // independent suffix after a copy, may start with literals
    std::vector<Copy> copies; // explicit new offset, possibly followed by repeats
    std::vector<int> previous; // also used by the forward pass during training

    // src[0..prefix) is already present immediately before DE on the target.
    explicit Parser(const Bytes& input, Format fmt = {}, int prefix = 0)
        : src(input), n(int(src.size())), start(prefix), format(fmt),
          gamma(n + 1), best(n + 1), copies(n + 1), previous(n) {
        if (start < 0 || start >= n || n > 65535)
            throw std::invalid_argument("invalid dictionary or block size");
        // Elias + command flag costs 2*bit_width bits, less a common first flag.
        for (int i = 1; i <= n; ++i) gamma[i] = gamma[i / 2] + unit;
        best[n] = {0, n};
    }

    // Only the first position of a matching run can win after a literal gap.
    // Moving the start left saves a byte and adds at most two length bits.
    static void repeat(Run& run, int start, Choice shortCopy, Cost fullLength,
                       std::vector<Copy>* trace = nullptr) {
        int next = 0;
        if (fullLength + run.tail.cost < shortCopy.cost) {
            shortCopy = {fullLength + run.tail.cost, run.end};
            next = run.tail.pos;
        }
        run.repeats.add(start, shortCopy.cost + 1);
        if (trace) (*trace)[start] = {shortCopy.pos, 0, next};
    }

    void optimize() {
        std::array<int, 256> head;
        head.fill(-1);
        for (int i = 0; i < n; ++i) {
            previous[i] = head[src[i]];
            head[src[i]] = i;
        }
        // A uniform block needs one literal and a repeat at the seeded distance.
        // Price suffixes after a copy too, since the trainer reads them.
        auto first = src.begin() + start;
        if (n - start > 1 && std::equal(first, src.end() - 1, first + 1)) {
            best[n - 1] = {byte + unit + 1, n};
            for (int i = n - 2; i > start; --i) {
                best[i] = {4 * unit + gamma[n - i - 1] + 1, i};
                copies[i] = {n, 1, 0};
            }
            best[start] = {byte + unit + gamma[n - start - 1] + 2, start};
            copies[start] = {start, 1, start + 1};
            return;
        }
        Targets literals;
        literals.add(n, 0);
        // A short end marker takes one of the 255 usable high codes.
        int window = format.window();
        std::vector<Run> runs(std::min(n, window) + 1);
        std::vector<Choice> explicitLen(n + 1), repeatLen(n + 1);
        for (int i = n - 1; i > start; --i) {
            Cost price = infinity;
            int measured = 0;
            for (int j = previous[i]; j >= 0 && i - j <= window; j = previous[j]) {
                int d = i - j;
                auto& run = runs[d];
                if (i + 1 == n || src[i + 1] != src[j + 1]) {
                    run.end = i + 1;
                    run.tail = run.repeats.after(run.end, gamma);
                }
                int length = run.end - i;
                // Prefix minima over all legal endpoints are shared by every distance.
                while (measured < length) {
                    int k = ++measured;
                    Cost suffix = best[i + k].cost;
                    repeatLen[k] = repeatLen[k - 1];
                    repeatLen[k].consider(gamma[k] + suffix, i + k);
                    if (k >= 2) {
                        explicitLen[k] = explicitLen[k - 1];
                        explicitLen[k].consider(gamma[k - 1] + suffix, i + k);
                    }
                }
                if (length >= 2) {
                    // A shorter copy followed by literals and a repeat can be
                    // extended through the gap or merged with that repeat.
                    Choice end = explicitLen[length];
                    int next = 0;
                    if (gamma[length - 1] + run.tail.cost < end.cost) {
                        end = {gamma[length - 1] + run.tail.cost, run.end};
                        next = run.tail.pos;
                    }
                    int high = format.highCode((d + 127) / 128);
                    Cost cost = 3 * unit + gamma[high] + end.cost + 1;
                    if (cost < price) {
                        price = cost;
                        copies[i] = {end.pos, d, next};
                    }
                }
                // Only distance 1 is seeded. Others need an earlier copy and a literal gap.
                bool needed = d == 1 ? i == start + 1 || src[i - 1] != src[j - 1]
                                     : j >= 3 && i >= start + 4 && src[i - 1] != src[j - 1];
                if (needed)
                    repeat(run, i, repeatLen[length], gamma[length]);
            }
            best[i] = literals.after(i, gamma);
            if (price != infinity) {
                best[i].consider(price, i);
                literals.add(i, price);
            }
        }
        // The first command is literal. The reader seeds the last distance with 1.
        best[start] = literals.after(start, gamma);
        Choice initial = runs[1].repeats.after(start, gamma);
        if (initial.cost < best[start].cost) {
            best[start] = {initial.cost, start};
            copies[start] = {start, 1, initial.pos};
        }
    }

    // Replay only a selected distance. This keeps memory linear even for long runs.
    void traceRepeats(int d, int first, std::vector<Copy>& trace) const {
        Run run;
        for (int i = n; i > first;) {
            --i;
            if (src[i] != src[i - d]) continue;
            run.end = i + 1;
            while (i > first && src[i - 1] == src[i - 1 - d]) --i;
            run.tail = run.repeats.after(run.end, gamma);
            Choice end;
            for (int j = i + 1; j <= run.end; ++j)
                end.consider(gamma[j - i] + best[j].cost, j);
            repeat(run, i, end, gamma[run.end - i], &trace);
        }
    }

    // Let the dictionary trainer observe the chosen copies, including repeats.
    template<class OnCopy>
    Writer encode(OnCopy onCopy) const {
        Writer out{{}, format};
        // Include the initial position so even a growing stream starts at or above DE.
        out.peak = start;
        std::vector<Copy> trace(n);
        for (int i = start; i < n;) {
            if (best[i].pos > i) {
                out.literals(src, i, best[i].pos);
                i = best[i].pos;
                if (i == n) break;
            }
            Copy c = copies[i];
            int distance = c.distance;
            if (i != start) {
                onCopy(i, c.end, distance);
                out.copy(distance, i, c.end);
            }
            i = c.end;
            if (c.repeat) traceRepeats(distance, c.repeat, trace);
            while (c.repeat) {
                out.literals(src, i, c.repeat);
                i = c.repeat;
                c = trace[i];
                onCopy(i, c.end, distance);
                out.copy(0, i, c.end);
                i = c.end;
            }
        }
        out.bit(true);
        int eof = format.eof;
        out.elias(eof, true);
        int bits = int(2 * (best[start].cost / unit)) - 1;
        for (; eof; eof >>= 1) bits += 2;
        if (int(out.data.size()) != (bits + 7) / 8)
            throw std::logic_error("inconsistent ZX0 parse");
        return out;
    }

    Writer encode() const { return encode([](int, int, int) {}); }
};
} // namespace tramazx
