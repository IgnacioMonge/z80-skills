// Greedy coverage of four-byte strings shared by independently decoded blocks.
#pragma once

#include "zx0.hpp"
#include <unordered_map>

namespace tramazx {

inline Bytes train(const std::vector<Bytes>& blocks, size_t limit) {
    // Votes count distinct blocks. Long flat runs already compress well locally.
    struct Word {
        size_t votes = 0, last = 0, active = 0;
    };
    std::unordered_map<uint32_t, Word> words;
    std::vector<std::vector<Word*>> grams(blocks.size());
    for (size_t j = 0; j < blocks.size(); ++j) {
        uint32_t key = 0;
        for (size_t i = 0; i < blocks[j].size(); ++i) {
            key = (key << 8) | blocks[j][i];
            if (i < 3) continue;
            Word& w = words[key];
            if (w.last != j + 1 && key != (key & 255) * 0x01010101u) {
                ++w.votes;
                w.last = j + 1;
            }
            grams[j].push_back(&w);
        }
    }

    Bytes result;
    while (limit - result.size() >= 4) {
        const size_t span = std::min<size_t>(96, limit - result.size());
        size_t best = 0;
        Bytes fragment;
        // Score each distinct word once per window. Suppress covered words
        // after every pick and put the most useful fragments closest to DE.
        for (size_t j = 0; j < blocks.size(); ++j) {
            auto& g = grams[j];
            size_t width = std::min(span - 3, g.size());
            size_t score = 0;
            for (size_t i = 0; i < g.size(); ++i) {
                if (g[i]->active++ == 0 && g[i]->votes > 1)
                    score += g[i]->votes;
                if (i >= width && --g[i - width]->active == 0 && g[i - width]->votes > 1)
                    score -= g[i - width]->votes;
                if (i + 1 < width || !score || score < best) continue;
                auto first = blocks[j].begin() + (i + 1 - width);
                auto last = first + width + 3;
                if (score > best || std::lexicographical_compare(first, last, fragment.begin(), fragment.end())) {
                    best = score;
                    fragment.assign(first, last);
                }
            }
            for (size_t i = g.size() - width; i < g.size(); ++i) --g[i]->active;
        }
        if (!best) break;
        result.insert(result.begin(), fragment.begin(), fragment.end());
        uint32_t key = 0;
        for (size_t i = 0; i < std::min(result.size(), fragment.size() + 3); ++i) {
            key = (key << 8) | result[i];
            if (i >= 3) words[key].votes = 0;
        }
    }
    if (result.empty()) throw std::runtime_error("no shared four-byte sequences");
    return result;
}
} // namespace tramazx
