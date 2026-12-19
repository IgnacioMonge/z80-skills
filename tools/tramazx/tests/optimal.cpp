// Independent small-input oracle. Enumerate the legal ZX0 commands in bits.
#include "../refine.hpp"
#include <iostream>
#include <random>

using tramazx::Bytes;

int elias(int n) {
    int bits = 1;
    while (n >>= 1) bits += 2;
    return bits;
}

int exhaustive(const Bytes& data, int eof, int prefix) {
    int n = int(data.size());
    // States immediately after a literal or copy, indexed by last distance.
    std::vector<std::vector<int>> literal(n + 1, std::vector<int>(n + 1, 1000000));
    auto copy = literal;
    for (int i = prefix + 1; i <= n; ++i)
        literal[i][1] = elias(i - prefix) + 8 * (i - prefix);
    for (int i = prefix + 1; i < n; ++i) {
        int any = 1000000;
        for (int d = 1; d <= i; ++d) {
            any = std::min({any, literal[i][d], copy[i][d]});
            for (int k = 1; k <= n - i; ++k)
                literal[i + k][d] = std::min(literal[i + k][d],
                                             copy[i][d] + 1 + elias(k) + 8 * k);
        }
        for (int d = 1; d <= i; ++d) {
            for (int k = 1; k <= n - i && data[i + k - 1] == data[i + k - 1 - d]; ++k) {
                int& result = copy[i + k][d];
                result = std::min(result, literal[i][d] + 1 + elias(k));
                if (k >= 2) {
                    int high = 1 + (d - 1) / 128;
                    if (high >= eof) ++high;
                    result = std::min(result, any + elias(high) + 8 + elias(k - 1));
                }
            }
        }
    }
    return 1 + elias(eof) + std::min(*std::min_element(literal[n].begin(), literal[n].end()),
                                     *std::min_element(copy[n].begin(), copy[n].end()));
}

void check(const Bytes& input, int eof = 256, int prefix = 0) {
    tramazx::Parser parser(input, {false, eof}, prefix);
    parser.optimize();
    int bits = exhaustive(input, eof, prefix);
    auto forward = tramazx::training::forward(parser, [](int, int, int, tramazx::Cost) {});
    if (forward.back() / tramazx::unit != parser.best[prefix].cost / tramazx::unit)
        throw std::logic_error("inconsistent forward training price");
    auto out = parser.encode();
    int padding = 0;
    for (int mask = out.mask; mask; mask >>= 1) ++padding;
    if (8 * int(out.data.size()) - padding != bits) {
        for (int v : input) std::cerr << v << ' ';
        throw std::logic_error("non-minimal bit count");
    }
}

// A rejected batch away from the best dictionary used to end this search at 849 bytes.
void check_restart() {
    std::mt19937 rng(116);
    Bytes tiles(14 * 8);
    for (auto& v : tiles) v = uint8_t(rng());
    tramazx::Samples blocks(16);
    for (auto& block : blocks) {
        for (int i = 0; i < 12; ++i) {
            auto first = tiles.begin() + 8 * (rng() % 14);
            block.insert(block.end(), first, first + 8);
        }
    }
    auto result = tramazx::trainMax(blocks, 48, {false, 2, true});
    if (result.total > 848) throw std::logic_error("premature end of dictionary search");
}

int main() {
    for (int n = 1; n <= 13; ++n) {
        Bytes input(n);
        for (int mask = 0; mask < (1 << n); ++mask) {
            for (int i = 0; i < n; ++i) input[i] = (mask >> i) & 1;
            check(input);
            if (n <= 10)
                for (int prefix = 1; prefix < n; ++prefix) check(input, 17, prefix);
        }
    }
    std::mt19937 rng(193);
    for (int i = 0; i < 1000; ++i) {
        Bytes input(14 + rng() % 48);
        for (auto& v : input) v = uint8_t(rng() % (2 + i % 8));
        check(input);
        check(input, 2, 1 + i % (input.size() - 1));
    }
    for (int d : {128, 129, 256, 257}) {
        Bytes input(d + 32);
        for (auto& v : input) v = uint8_t(rng());
        std::copy_n(input.begin(), 32, input.begin() + d);
        check(input);
        check(input, 2);
        check(input, 2, d);
    }
    check_restart();
    std::cout << "Minimum bit counts and dictionary search restart verified\n";
}
