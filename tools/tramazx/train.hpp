// Cover byte strings shared by independently decoded blocks.
#pragma once

#include "zx0.hpp"
#include <unordered_map>
#include <utility>

namespace tramazx {
using Samples = std::vector<Bytes>;

namespace training {
constexpr size_t span = 48;

inline Bytes prefixed(const Bytes& dict, const Bytes& block) {
    Bytes raw = dict;
    raw.insert(raw.end(), block.begin(), block.end());
    return raw;
}

// Estimate a copy's value from the difference between two optimal suffix
// costs. Eight cost units allow 16 bits for the offset and length.
inline Cost saving(const Parser& p, int i, int end) {
    return (p.best[i].cost - p.best[end].cost) / unit - 8;
}

struct Word {
    size_t votes = 0, last = 0, active = 0;
    Cost score = 0, peak = 0;

    void weigh(size_t sample, Cost gain) {
        if (last != sample) {
            last = sample;
            peak = 0;
        }
        if (gain > peak) {
            score += gain - peak;
            peak = gain;
        }
    }
};

// Fast training counts distinct blocks. The slower pass scores each shared
// word by its most expensive occurrence in each block, given the current prefix.
inline Bytes cover(const Samples& blocks, size_t limit, const Format* format) {
    const size_t width = format ? 5 : 4;
    const uint64_t mask = (uint64_t{1} << (8 * width)) - 1;
    std::unordered_map<uint64_t, Word> words;
    std::vector<std::vector<Word*>> grams(blocks.size());
    for (size_t j = 0; j < blocks.size(); ++j) {
        uint64_t key = 0;
        for (size_t i = 0; i < blocks[j].size(); ++i) {
            key = ((key << 8) | blocks[j][i]) & mask;
            if (i + 1 < width) continue;
            Word& w = words[key];
            // Long flat runs already compress well locally.
            if (w.last != j + 1 && key != (key & 255) * (mask / 255)) {
                ++w.votes;
                w.last = j + 1;
                if (w.votes > 1) w.score = Cost(w.votes);
            }
            grams[j].push_back(&w);
        }
    }

    Bytes result;
    size_t refresh = 0;
    while (limit - result.size() >= width) {
        if (format && result.size() >= refresh) {
            // Reprice in batches. Bound the number of passes for large inputs.
            refresh = result.size() + std::max(5 * span, limit / 8);
            for (auto& pair : words) {
                pair.second.score = 0;
                pair.second.last = 0;
            }
            for (size_t j = 0; j < blocks.size(); ++j) {
                if (grams[j].empty()) continue;
                Bytes raw = prefixed(result, blocks[j]);
                Parser p(raw, *format, int(result.size()));
                p.optimize();
                for (size_t i = 0; i < grams[j].size(); ++i) {
                    Word& w = *grams[j][i];
                    if (w.votes < 2) continue;
                    int at = p.start + int(i);
                    w.weigh(j + 1, saving(p, at, at + int(width)));
                }
            }
        }
        const size_t length = std::min(format ? span : 2 * span, limit - result.size());
        Cost best = 0;
        Bytes fragment;
        // Score each distinct word once per window. Suppress covered words
        // after every pick and put the most useful fragments closest to DE.
        for (size_t j = 0; j < blocks.size(); ++j) {
            auto& g = grams[j];
            size_t count = std::min(length - width + 1, g.size());
            Cost score = 0;
            for (size_t i = 0; i < g.size(); ++i) {
                if (g[i]->active++ == 0) score += g[i]->score;
                if (i >= count && --g[i - count]->active == 0) score -= g[i - count]->score;
                if (i + 1 < count || !score || score < best) continue;
                auto first = blocks[j].begin() + (i + 1 - count);
                auto last = first + count + width - 1;
                if (score > best || std::lexicographical_compare(first, last, fragment.begin(), fragment.end())) {
                    best = score;
                    fragment.assign(first, last);
                }
            }
            for (size_t i = g.size() - count; i < g.size(); ++i) --g[i]->active;
        }
        if (!best) break;
        result.insert(result.begin(), fragment.begin(), fragment.end());
        uint64_t key = 0;
        for (size_t i = 0; i < std::min(result.size(), fragment.size() + width - 1); ++i) {
            key = ((key << 8) | result[i]) & mask;
            if (i + 1 < width) continue;
            if (auto it = words.find(key); it != words.end()) it->second = {};
        }
    }
    return result;
}

// Compress against an oversized draft. Protect both the bytes that are read
// and the links between consecutive bytes of a match. Removing either end
// of a link cancels its bonus on the other end.
inline Bytes prune(const Samples& blocks, Format format, const Bytes& draft, size_t limit) {
    if (draft.size() <= limit) return draft;
    format.shortReader = false;  // Only finished candidates must fit the reader.
    std::vector<Cost> value(draft.size()), link(draft.size());
    for (const Bytes& block : blocks) {
        Bytes raw = prefixed(draft, block);
        Parser base(block, format), trial(raw, format, int(draft.size()));
        base.optimize();
        trial.optimize();
        trial.encode([&](int i, int end, int distance) {
            if (i - distance >= trial.start) return;
            Cost gain = saving(base, i - trial.start, end - trial.start);
            Cost weight = 256 * std::max<Cost>(1, gain) / (end - i);
            int last = std::min(trial.start, end - distance);
            for (int j = i - distance; j < last; ++j) {
                value[j] += weight;
                if (j + 1 < last) link[j] += 5 * weight;
            }
        });
    }
    for (size_t i = 1; i < value.size(); ++i) {
        value[i - 1] += link[i - 1];
        value[i] += link[i - 1];
    }
    for (size_t left = draft.size(); left > limit; --left) {
        size_t i = std::min_element(value.begin(), value.end()) - value.begin();
        value[i] = infinity;
        if (i && value[i - 1] != infinity) value[i - 1] -= link[i - 1];
        if (i + 1 < value.size() && value[i + 1] != infinity) value[i + 1] -= link[i];
    }
    Bytes result;
    for (size_t i = 0; i < draft.size(); ++i)
        if (value[i] != infinity) result.push_back(draft[i]);
    return result;
}
} // namespace training

inline Bytes train(const Samples& blocks, size_t limit) {
    Bytes result = training::cover(blocks, limit, nullptr);
    if (result.empty()) throw std::runtime_error("no shared four-byte sequences");
    return result;
}

struct TrainingResult {
    Bytes dictionary;
    Cost total = infinity;
    Cost units = 0;
};

namespace training {
inline TrainingResult measure(const Samples& blocks, Format format, const Bytes& dict,
                              Cost ceiling = infinity, std::string* rejection = nullptr) {
    if (dict.empty()) return {};
    Cost total = dict.size(), units = 0;
    for (size_t i = 0; i < blocks.size(); ++i) {
        Bytes raw = prefixed(dict, blocks[i]);
        Parser p(raw, format, int(dict.size()));
        p.optimize();
        try {
            total += p.encode().data.size();
        } catch (const ShortReaderError& e) {
            if (rejection) *rejection = "sample " + std::to_string(i + 1) + ": " + e.what();
            return {};
        }
        if (total > ceiling) return {};
        units += p.best[p.start].cost / unit;
    }
    return {dict, total, units};
}
} // namespace training

inline TrainingResult trainBest(const Samples& blocks, size_t limit, Format format,
                                const Bytes& seed = {}) {
    size_t largest = 0;
    for (const Bytes& block : blocks) largest = std::max(largest, block.size());
    size_t room = std::min<size_t>(format.window(), 65535 - largest);
    if (room < 4 && (seed.empty() || !room))
        throw std::runtime_error("no room for a dictionary before the largest sample");
    limit = std::min(limit, room);
    TrainingResult best;
    std::string rejection;
    auto consider = [&](const Bytes& dict) {
        if (dict == best.dictionary) return;
        auto candidate = training::measure(blocks, format, dict, best.total, &rejection);
        if (candidate.total < best.total ||
            (candidate.total == best.total && dict.size() < best.dictionary.size()))
            best = std::move(candidate);
    };
    consider(seed.empty() ? train(blocks, limit) : training::cover(blocks, limit, nullptr));
    // Reserve a third extra for pruning, rounded up to whole fragments.
    const size_t span = training::span;
    size_t draftSize = (4 * limit + 3 * span - 1) / (3 * span) * span;
    Bytes draft = training::cover(blocks, std::min(room, draftSize), &format);
    consider(training::prune(blocks, format, draft, limit));
    if (draft.size() > limit) consider(Bytes(draft.end() - limit, draft.end()));
    // Keep valid long prefixes. Only retry if the normal candidates failed.
    size_t reach = format.shortWindow();
    if (format.shortReader && best.dictionary.empty() && limit > 4 && largest + limit > reach) {
        // A block can exceed the window and still use only short copies.
        size_t retry = largest + 4 <= reach ? reach - largest : std::max<size_t>(4, limit / 2);
        consider(training::cover(blocks, retry, nullptr));
    }
    if (seed.size() <= limit) {
        consider(seed);
    } else {
        // Cutting at the front preserves distances to DE. Also try interior
        // cuts, bounding the number of full encodes for large dictionaries.
        size_t cut = seed.size() - limit, stride = std::max(cut, (limit + 127) / 128);
        for (size_t i = 0; i <= limit; i += stride) {
            Bytes smaller = seed;
            smaller.erase(smaller.begin() + i, smaller.begin() + i + cut);
            consider(smaller);
        }
    }
    if (best.dictionary.empty()) throw std::runtime_error("last candidate rejected at " + rejection);
    return best;
}
} // namespace tramazx
