#include "refine.hpp"
#include <charconv>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <string>

namespace fs = std::filesystem;

static int number(const std::string& value, int low, int high) {
    int n = 0;
    auto end = value.data() + value.size();
    auto result = std::from_chars(value.data(), end, n);
    if (result.ec != std::errc{} || result.ptr != end || n < low || n > high)
        throw std::runtime_error("expected a number in " + std::to_string(low) + ".." + std::to_string(high));
    return n;
}

static void appendFile(tramazx::Bytes& data, const fs::path& path, size_t limit) {
    if (path.native()[0] == '-') throw std::runtime_error("options must come before file names");
    auto size = fs::file_size(path);
    if (!size || size > limit)
        throw std::runtime_error(path.string() + " must be 1.." + std::to_string(limit) + " bytes");
    auto offset = data.size();
    data.resize(offset + size);
    std::ifstream in(path, std::ios::binary);
    if (!in.read(reinterpret_cast<char*>(data.data() + offset), size) || in.peek() != EOF)
        throw std::runtime_error("cannot read " + path.string());
}

static void save(const fs::path& output, const tramazx::Bytes& data) {
    std::ofstream out(output, std::ios::binary);
    bool opened = out.is_open();
    out.write(reinterpret_cast<const char*>(data.data()), data.size());
    out.close();
    if (out) return;
    // A truncated file would look like a finished stream or dictionary. Keep a link to it.
    std::error_code ec;
    if (opened && fs::is_regular_file(output, ec)) fs::remove(fs::canonical(output, ec), ec);
    throw std::runtime_error("cannot write output");
}

int main(int argc, char** argv) try {
    using namespace tramazx;
    bool force = false;
    fs::path dictionary;
    Format format;
    int i = 1;
    for (; i < argc; ++i) {
        std::string arg = argv[i];
        if (arg == "-f") force = true;
        else if (arg == "--dict" && dictionary.empty() && i + 1 < argc && *argv[i + 1])
            dictionary = argv[++i];
        else if (arg == "--v2" && format.eof == 256) format.v2 = true;
        else if (arg == "--short") format.shortReader = true;
        else if (arg == "--compact" && !format.v2 && format.eof == 256 && i + 1 < argc)
            format.eof = number(argv[++i], 2, 255);
        else if ((arg == "--train" || arg == "--train-best" || arg == "--train-max") &&
                 i + 4 < argc && (dictionary.empty() || arg == "--train-max")) {
            if (format.shortReader && format.eof == 256) break;
            if (arg == "--train" && (format.v2 || format.eof != 256)) break;
            int limit = number(argv[++i], 4, 32512);
            fs::path output = argv[++i];
            bool exists = fs::exists(output);
            if (*argv[i] == '-' || !output.has_filename() || (exists && !fs::is_regular_file(output)) ||
                (output.has_parent_path() && !fs::is_directory(output.parent_path())))
                throw std::runtime_error("invalid dictionary output path: " + output.string());
            if (exists && !force) throw std::runtime_error("output exists (use -f to replace it)");
            Bytes seed;
            // Read before calling equivalent(), whose error for a missing file is unclear.
            if (!dictionary.empty()) {
                appendFile(seed, dictionary, format.window());
                if (exists && fs::equivalent(output, dictionary))
                    throw std::runtime_error("dictionary equals output");
            }
            Samples blocks;
            while (++i < argc) {
                appendFile(blocks.emplace_back(), argv[i], 65535);
                if (exists && fs::equivalent(output, argv[i]))
                    throw std::runtime_error("training input equals output");
            }
            TrainingResult result;
            if (arg == "--train") result = {train(blocks, limit), 0};
            else if (arg == "--train-best") result = trainBest(blocks, limit, format);
            else result = trainMax(blocks, limit, format, seed);
            save(output, result.dictionary);
            auto size = result.dictionary.size();
            std::cout << "Dictionary: " << size << " bytes from " << blocks.size() << " blocks\n";
            if (result.total)
                std::cout << "Packed samples: " << result.total - size << " bytes ("
                          << result.total << " with dictionary)\n";
            return 0;
        } else break;
    }
    if (i == argc || argc - i > 2 || argv[i][0] == '-' || argv[argc - 1][0] == '-' ||
        (format.shortReader && format.eof == 256)) {
        std::cerr << "Usage: tramazx [-f] [--v2 | --compact N [--short]] [--dict file] input [output]\n"
                     "       tramazx [-f] --train max_bytes output sample1 sample2 [...]\n"
                     "       tramazx [-f] [--v2 | --compact N [--short]] --train-best max_bytes output sample1 sample2 [...]\n"
                     "       tramazx [-f] [--v2 | --compact N [--short]] [--dict seed] --train-max max_bytes output sample1 sample2 [...]\n";
        return 1;
    }
    fs::path input = argv[i];
    const char* suffix = format.eof < 256 ? ".tzc" : ".zx0";
    fs::path output = i + 1 < argc ? fs::path(argv[i + 1]) : fs::path(input).concat(suffix);
    Bytes raw;
    if (!dictionary.empty()) appendFile(raw, dictionary, format.window());
    int prefix = int(raw.size());
    appendFile(raw, input, 65535 - prefix);
    if (fs::exists(output)) {
        if (fs::equivalent(input, output)) throw std::runtime_error("input equals output");
        if (!dictionary.empty() && fs::equivalent(dictionary, output))
            throw std::runtime_error("dictionary equals output");
        if (!force) throw std::runtime_error("output exists (use -f to replace it)");
    }
    Parser parser(raw, format, prefix);
    parser.optimize();
    Writer packed = parser.encode();
    save(output, packed.data);
    int delta = packed.peak + int(packed.data.size()) - int(raw.size());
    std::cout << "File compressed from " << raw.size() - prefix << " to " << packed.data.size()
              << " bytes! (delta " << delta << ")\n";
    return 0;
} catch (const std::exception& e) {
    std::cerr << "tramazx: " << e.what() << '\n';
    return 1;
}
