// Optional PC-only dictionary search. Only the ordinary encoder can accept a trial.
#pragma once

#include "train.hpp"
#include <cstdlib>
#include <functional>
#include <future>
#include <limits>
#include <numeric>
#include <set>
#include <tuple>

namespace tramazx::training {
// Price the prefix before a new distance. Reverse the coordinates so Targets
// can price literal gaps and repeats just as in the backwards parser.
template<class OnMatch>
std::vector<Cost> forward(const Parser& p, OnMatch match) {
    const auto& src = p.src;
    const auto& g = p.gamma;
    int n = p.n, window = p.format.window();
    std::vector<Cost> prefix(n + 1, infinity), lengths(n + 1, infinity);
    std::vector<Run> runs(std::min(n, window) + 1);
    Targets literals;
    literals.add(n - p.start, 0);
    runs[1].repeats.add(n - p.start, 0);
    for (int end = p.start + 1; end <= n; ++end) {
        int i = end - 1, longest = 0, second = 0;
        Cost best = infinity;
        int first = i == p.start ? -1 : p.previous[i];
        for (int j = first; j >= 0 && i - j <= window; j = p.previous[j]) {
            int d = i - j;
            auto& r = runs[d];
            if (i == p.start + 1 || !j || src[i - 1] != src[j - 1]) {
                r.end = i;
                r.tail = r.repeats.after(n - i, g);
            }
            int len = end - r.end;
            Cost offset = 3 * unit + g[p.format.highCode((d + 127) / 128)];
            // Price short alternatives from the two nearest sources of each length.
            // The chosen copy can exclude one of them.
            for (int k = std::max(2, second + 1); k <= std::min(len, 16); ++k)
                match(end - k, end, d, prefix[end - k] + offset + g[k - 1]);
            second = std::max(second, std::min(len, longest));
            while (longest < len) {
                int k = ++longest;
                if (k >= 2) lengths[k] = std::min(lengths[k - 1], prefix[end - k] + g[k - 1]);
            }
            Cost cost = std::min(r.tail.cost + g[len], lengths[len] + offset) + 1;
            if (cost >= infinity) continue;
            if (end < n && src[end] != src[j + 1]) r.repeats.add(n - end, cost);
            best = std::min(best, cost);
        }
        prefix[end] = std::min(best, literals.after(n - end, g).cost);
        if (best < infinity) literals.add(n - end, best);
    }
    return prefix;
}

struct Position {
    std::array<Cost, 256> replace{}, insert{};
    Cost join = 0, lost = 0, hits = 0, split = 0, repeats = 0, links = 0;
};

struct Edits {
    std::vector<Position> at;
    std::vector<std::pair<int, int>> copies;

    explicit Edits(int size) : at(size + 1) {}

    void observe(const Bytes& dict, const Bytes& block, Format format) {
        Bytes src = prefixed(dict, block);
        int m = int(dict.size()), n = int(src.size());
        Parser p(src, format, m);
        p.optimize();
        std::vector<int> ref(n);
        // A cut between copies with the same offset can also break the repeat.
        int last = -1, distance = 0;
        p.encode([&](int i, int end, int d) {
            int j = i - d;
            if (last >= 0 && distance == d) {
                for (int t = last; t <= std::min(m, j); ++t) ++at[t].repeats;
            } else if (j < m) copies.emplace_back(j, d);
            for (int t = i; t < end && t - d < m; ++t) ref[t] = d;
            last = end - d < m ? end - d : -1;
            distance = d;
        });

        // Losing a byte needs an alternative copy or a literal. Splitting a
        // match at a gap can instead keep the two halves as separate copies.
        std::vector<Cost> lost(n, infinity), split(n, infinity);
        auto prefix = forward(p, [&](int i, int end, int d, Cost cost) {
            cost += p.best[end].cost;
            for (int t = i; t < end; ++t) {
                if (ref[t] == d) continue;
                lost[t] = std::min(lost[t], cost);
                if (t > i) split[t] = std::min(split[t], cost);
            }
        });
        Cost full = p.best[m].cost / unit;
        for (int i = m + 1; i < n; ++i) {
            if (!ref[i]) continue;
            auto& pos = at[i - ref[i]];
            Cost literal = prefix[i] + 5 * unit + p.best[i + 1].cost;
            ++pos.hits;
            pos.lost += std::min(lost[i], literal) / unit - full;
            if (ref[i] == ref[i - 1]) {
                pos.split += std::min(split[i], prefix[i] + p.best[i].cost) / unit - full;
                ++pos.links;
            }
        }

        // Join matching runs across one edit. The local bounds only affect
        // estimates. measure() always uses the complete parse.
        constexpr int reach = 12;
        std::vector<int> left(m + 1);
        for (int i = m + 1; i < n; ++i) {
            int next = 0;
            int value = src[i];
            int following = i + 1 < n ? src[i + 1] : -1;
            for (int j = 0; j <= m; ++j) {
                int l = left[j];
                left[j] = next;
                bool same = j < m && value == src[j];
                next = same ? std::min(l + 1, reach) : 0;
                if (same) continue;
                // skip and take count bytes in the new and old prefix respectively.
                auto gain = [&](int skip, int take) {
                    int d = i - j + skip - take;
                    if (d > format.window()) return Cost{0};
                    int r = 0;
                    while (r < reach && i + skip + r < n && j + take + r < m &&
                           src[i + skip + r] == src[j + take + r]) ++r;
                    Cost offset = 3 * unit + p.gamma[format.highCode((d + 127) / 128)];
                    Cost best = 0;
                    for (int a = 1 - skip; a <= l; ++a) {
                        Cost cost = prefix[i - a] + offset;
                        for (int z = std::max(1 - skip, 2 - skip - a); z <= r; ++z) {
                            Cost trial = cost + p.gamma[a + z + skip - 1] + p.best[i + skip + z].cost;
                            best = std::max(best, full - trial / unit);
                        }
                    }
                    return best;
                };
                if (j < m && (l || (j + 1 < m && following == src[j + 1])))
                    if (Cost g = gain(1, 1)) at[j].replace[value] += g;
                if (l || (j < m && following == src[j]))
                    if (Cost g = gain(1, 0)) at[j].insert[value] += g;
                if (l && j + 1 < m && value == src[j + 1])
                    if (Cost g = gain(0, 1)) at[j].join += g;
            }
        }
    }

    void combine(const Edits& other) {
        copies.insert(copies.end(), other.copies.begin(), other.copies.end());
        for (size_t j = 0; j < at.size(); ++j) {
            auto& out = at[j];
            const auto& in = other.at[j];
            out.hits += in.hits;
            out.join += in.join;
            out.lost += in.lost;
            out.split += in.split;
            out.repeats += in.repeats;
            out.links += in.links;
            for (int c = 0; c < 256; ++c) {
                out.replace[c] += in.replace[c];
                out.insert[c] += in.insert[c];
            }
        }
    }

    // Select isolated substitutions or balance insertions with deletions.
    struct Edit {
        Cost gain;
        int pos, value; // -1 deletes
        bool operator<(const Edit& e) const {
            return std::tie(gain, pos, value) > std::tie(e.gain, e.pos, e.value);
        }
    };
    void change(const Bytes& dict, int weight, int count, int rank, std::vector<Bytes>& trials) const {
        std::vector<Edit> sub, add, drop;
        int n = int(dict.size());
        for (int j = 0; j <= n; ++j) {
            const auto& p = at[j];
            auto a = std::max_element(p.insert.begin(), p.insert.end());
            if (*a) add.push_back({8 * (*a) - weight * (p.split + p.repeats) - p.links,
                                   j, int(a - p.insert.begin())});
            if (j == n) break;
            auto s = std::max_element(p.replace.begin(), p.replace.end());
            if (*s) sub.push_back({8 * (*s) - weight * p.lost - p.hits,
                                   j, int(s - p.replace.begin())});
            Cost loss = p.lost + std::max(p.repeats, at[j + 1].repeats);
            drop.push_back({8 * p.join - weight * loss - p.hits, j, -1});
        }
        std::vector<Edit> chosen;
        auto select = [&](std::vector<Edit>& edits, int skip) {
            std::sort(edits.begin(), edits.end());
            for (auto e : edits) {
                auto close = [&](Edit q) { return std::abs(e.pos - q.pos) <= 3; };
                if (std::any_of(chosen.begin(), chosen.end(), close)) continue;
                if (skip-- > 0) continue;
                chosen.push_back(e);
                if (int(chosen.size()) == count) break;
            }
        };
        select(sub, rank);
        auto& next = trials.emplace_back(dict);
        for (auto e : chosen) next[e.pos] = uint8_t(e.value);
        chosen.clear();
        select(add, weight % 2 ? rank : 0);
        if (chosen.empty()) return;
        count = int(chosen.size()) * 2;
        select(drop, weight % 2 ? 0 : rank);
        if (int(chosen.size()) != count) return;
        auto& moved = trials.emplace_back(dict);
        std::sort(chosen.begin(), chosen.end(), [](Edit a, Edit b) { return a.pos > b.pos; });
        for (auto e : chosen) {
            if (e.value >= 0) moved.insert(moved.begin() + e.pos, uint8_t(e.value));
            else moved.erase(moved.begin() + e.pos);
        }
    }

    // Moving runs nearer to DE can shorten their Elias distances. Consider
    // rotations at weak links, including both ends of the dictionary.
    void reorder(const Bytes& dict, Format format, int weight, std::vector<Bytes>& trials) const {
        // Each copy contributes at most seven thresholds to a cumulative row.
        if (copies.size() <= size_t(std::numeric_limits<int32_t>::max() / 7))
            reorderWithCounts<int32_t>(dict, format, weight, trials);
        else
            reorderWithCounts<Cost>(dict, format, weight, trials);
    }

    template<class Count>
    void reorderWithCounts(const Bytes& dict, Format format, int weight, std::vector<Bytes>& trials) const {
        int n = int(dict.size()), count = std::min(48 + 16 * weight, n + 1);
        std::vector<int> cuts(n + 1);
        std::iota(cuts.begin(), cuts.end(), 0);
        auto loss = [&](int j) { return j && j < n ? 2 * at[j].links + at[j].repeats : 0; };
        auto key = [&](int j) { return std::make_pair(loss(j), j); };
        std::partial_sort(cuts.begin() + 1, cuts.begin() + count - 1, cuts.end() - 1,
                          [&](int a, int b) { return key(a) < key(b); });
        cuts.resize(count);
        cuts.back() = n;
        std::sort(cuts.begin(), cuts.end());

        // Each power of two crossed by the high code saves one cost unit.
        size_t width = 2 * n + 1;
        std::vector<Count> saved(count * width);
        auto counts = [&](size_t i) { return saved.data() + i * width; };
        for (auto [j, d] : copies) {
            auto* row = counts(std::upper_bound(cuts.begin(), cuts.end(), j) - cuts.begin());
            for (int high = 2; high <= 128; high *= 2) {
                int boundary = 128 * (high - 1 - (high > format.eof));
                int x = n + d - boundary;
                if (x <= 0) break;
                if (x > 2 * n) continue;
                ++row[x];
                if (x <= n) --row[0];
            }
        }
        for (int i = 1; i < count; ++i) {
            auto* row = counts(i);
            const auto* previous = counts(i - 1);
            std::partial_sum(row, row + width, row);
            for (size_t j = 0; j < width; ++j) row[j] += previous[j];
        }
        std::vector<std::tuple<Cost, int, int, int>> top;
        for (int i = 0; i < count; ++i) {
            for (int j = i + 1; j < count; ++j) {
                for (int k = j + 1; k < count; ++k) {
                    int a = cuts[i], b = cuts[j], c = cuts[k];
                    int u = n + c - b, v = n + a - b;
                    Cost gain = 8 * (Cost(counts(j)[u]) - counts(i)[u] + counts(k)[v] - counts(j)[v])
                              - weight * (loss(a) + loss(b) + loss(c));
                    if (top.size() == 3 && gain <= std::get<0>(top.back())) continue;
                    top.emplace_back(gain, a, b, c);
                    std::sort(top.rbegin(), top.rend());
                    if (top.size() > 3) top.pop_back();
                }
            }
        }
        for (auto [score, a, b, c] : top) {
            auto& h = trials.emplace_back(dict);
            std::rotate(h.begin() + a, h.begin() + b, h.begin() + c);
        }
    }
};

// Each worker has its own counters. Limit extra copies for large dictionaries.
inline Edits profile(const Samples& blocks, const Bytes& d, Format format, std::launch policy) {
    size_t tasks = policy == std::launch::deferred ? 1 :
        std::min({size_t(5), 1 + blocks.size() / 16, 1 + 8192 / d.size()});
    auto scan = [&](size_t i) {
        Edits e(int(d.size()));
        for (; i < blocks.size(); i += tasks) e.observe(d, blocks[i], format);
        return e;
    };
    std::vector<std::future<Edits>> partial;
    for (size_t i = 1; i < tasks; ++i) partial.push_back(std::async(scan, i));
    auto edits = scan(0);
    for (auto& f : partial) edits.combine(f.get());
    return edits;
}
} // namespace tramazx::training

namespace tramazx {
inline TrainingResult trainMax(const Samples& blocks, size_t limit, Format format,
                               const Bytes& seed = {}) {
    auto best = trainBest(blocks, limit, format, seed);
    auto current = best;
    // On small sample sets starting threads costs more than encoding.
    size_t bytes = 0;
    for (const auto& block : blocks) bytes += block.size();
    auto policy = bytes < 4096 ? std::launch::deferred : std::launch::async | std::launch::deferred;
    std::set<Bytes> tried{best.dictionary};
    for (int step = 0, stale = 0; step < 256 && stale < 32; ++step) {
        const auto& d = current.dictionary;
        auto edits = training::profile(blocks, d, format, policy);
        std::vector<Bytes> trials;
        // Start with several edits at once, then try alternatives to the
        // top-ranked byte as improvements slow down. Weights are in eighths.
        int batch = std::max(1, std::min(int(d.size() / 32), 80 / (5 + step * 2 + stale * 6)));
        edits.reorder(d, format, 1 + step % 6, trials);
        edits.change(d, 8, batch, 0, trials);
        edits.change(d, 5, std::max(1, batch / 2), 0, trials);
        edits.change(d, 12, 1, 0, trials);
        for (int i = 0; i < 5; ++i)
            edits.change(d, 4 + (step + i * 5) % 12, 1, 1 + (step + i * 3) % (4 + 2 * stale), trials);
        // Explore a few temporarily larger candidates. Resolve in insertion
        // order so scheduling cannot break ties.
        std::vector<std::future<TrainingResult>> scores;
        for (auto& trial : trials) {
            if (!tried.insert(trial).second) continue;
            scores.push_back(std::async(policy, training::measure, std::cref(blocks), format,
                                        std::cref(trial), best.total + 32, nullptr));
            if (scores.size() == 10) break;
        }
        ++stale;
        TrainingResult next;
        for (auto& score : scores) {
            auto result = score.get();
            if (std::tie(result.total, result.units) < std::tie(next.total, next.units))
                next = std::move(result);
        }
        if (next.dictionary.empty()) {
            if (scores.empty() && current.dictionary == best.dictionary) break;
            current = best;
            continue;
        }
        if (std::tie(next.total, next.units) < std::tie(best.total, best.units)) {
            best = next;
            stale = 0;
        }
        if (stale && stale % 4 == 0) current = best;
        else current = std::move(next);
    }
    return best;
}
} // namespace tramazx
