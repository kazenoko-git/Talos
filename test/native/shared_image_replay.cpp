// Native test driver for the unchanged clocked quad-SPI RTL.
#include "Vtop.h"
#include "Vtop___024root.h"
#include "verilated.h"
#include <array>
#include <chrono>
#include <cstdint>
#include <fstream>
#include <iostream>
#include <stdexcept>
#include <string>

class Replay {
    VerilatedContext context;
    Vtop top{&context};
public:
    Vtop___024root& signals = *top.rootp;
    void cycles(unsigned count) {
        for (unsigned i = 0; i < count; ++i) {
            signals.tb_spiking_system__DOT__clk = 0;
            top.eval();
            context.timeInc(12500);
            signals.tb_spiking_system__DOT__clk = 1;
            top.eval();
            context.timeInc(12500);
        }
    }
    void begin() {
        signals.tb_spiking_system__DOT__host_cs_n = 0;
        top.eval();
        cycles(8);
    }
    void end() {
        cycles(8);
        signals.tb_spiking_system__DOT__host_cs_n = 1;
        top.eval();
        cycles(8);
    }
    uint8_t byte(uint8_t value) {
        uint8_t received = 0;
        for (int bit = 7; bit >= 0; --bit) {
            signals.tb_spiking_system__DOT__host_mosi = (value >> bit) & 1;
            cycles(8);
            signals.tb_spiking_system__DOT__host_sck = 1;
            top.eval();
            received = (received << 1) | signals.tb_spiking_system__DOT__host_miso;
            cycles(8);
            signals.tb_spiking_system__DOT__host_sck = 0;
            top.eval();
        }
        return received;
    }
    void write(uint8_t address, uint8_t value) {
        begin();
        byte(address);
        byte(value);
        end();
    }
    uint64_t read(uint8_t address, unsigned size = 1) {
        begin();
        byte(0x80 | address);
        uint64_t value = 0;
        for (unsigned i = 0; i < size; ++i) value |= uint64_t(byte(0)) << (8 * i);
        end();
        return value;
    }
    uint8_t idle() {
        for (unsigned i = 0; i < 500; ++i) {
            uint8_t status = read(0);
            if (!(status & 3)) return status;
            cycles(1000);
        }
        throw std::runtime_error("SPI operation did not complete");
    }
    void address(unsigned value) {
        write(0x20, value & 255);
        write(0x21, (value >> 8) & 255);
        write(0x22, value >> 16);
    }
    void upload(const std::array<uint8_t, 1152>& image) {
        signals.tb_spiking_system__DOT__clk = 0;
        signals.tb_spiking_system__DOT__rst_n = 0;
        signals.tb_spiking_system__DOT__host_cs_n = 1;
        signals.tb_spiking_system__DOT__host_sck = 0;
        signals.tb_spiking_system__DOT__host_mosi = 0;
        top.eval();
        cycles(5);
        signals.tb_spiking_system__DOT__rst_n = 1;
        cycles(400);
        if (read(6) != 64 || read(7) != 8) throw std::runtime_error("Wrong RTL dimensions");
        for (unsigned i = 0; i < image.size(); ++i) {
            address(i);
            write(0x23, image[i]);
            write(0x24, 2);
            if (!(idle() & 16)) throw std::runtime_error("Upload completion missing");
        }
        for (unsigned i = 0; i < image.size(); ++i) {
            address(i);
            write(0x24, 1);
            if (!(idle() & 16) || read(0x23) != image[i])
                throw std::runtime_error("Image readback mismatch");
        }
        if (!signals.tb_spiking_system__DOT__u_memory__DOT__quad)
            throw std::runtime_error("SRAM not in quad mode");
    }
    bool episode(std::istream& input, unsigned index, std::ostream& predictions) {
        uint8_t label;
        input.read(reinterpret_cast<char*>(&label), 1);
        if (!input) return false;
        write(0, 8);
        write(0, 2);
        if (!(idle() & 4)) throw std::runtime_error("Clear failed");
        uint64_t final_spikes = 0;
        for (unsigned step = 0; step < 73; ++step) {
            uint16_t frame;
            uint64_t expected_spikes;
            std::array<int16_t, 64> expected_membrane;
            input.read(reinterpret_cast<char*>(&frame), sizeof(frame));
            input.read(reinterpret_cast<char*>(&expected_spikes), sizeof(expected_spikes));
            input.read(reinterpret_cast<char*>(expected_membrane.data()), sizeof(expected_membrane));
            if (!input) throw std::runtime_error("Truncated expected state");
            write(1, frame & 255);
            write(2, frame >> 8);
            write(0, 1);
            cycles(23400);
            uint8_t status = idle();
            if (!(status & 8) || (status & 32)) throw std::runtime_error("Step failed");
            final_spikes = read(8, 8);
            if (final_spikes != expected_spikes)
                throw std::runtime_error("Spike mismatch at episode " + std::to_string(index) +
                                         " step " + std::to_string(step));
            for (unsigned n = 0; n < 64; ++n) {
                auto& memory = signals.tb_spiking_system__DOT__u_memory__DOT__mem;
                uint16_t actual = memory[1024 + 2 * n] | (uint16_t(memory[1025 + 2 * n]) << 8);
                if (actual != uint16_t(expected_membrane[n]))
                    throw std::runtime_error("Membrane mismatch at episode " + std::to_string(index) +
                                             " step " + std::to_string(step) +
                                             " neuron " + std::to_string(n));
            }
            write(0, 8);
        }
        predictions.put(char(final_spikes >> 63));
        return true;
    }
};

int main(int argc, char** argv) {
    try {
        if (argc != 4) throw std::runtime_error("Usage: replay image expected predictions");
        std::ifstream image_file(argv[1], std::ios::binary);
        std::array<uint8_t, 1152> image;
        image_file.read(reinterpret_cast<char*>(image.data()), image.size());
        if (image_file.gcount() != image.size()) throw std::runtime_error("Invalid SRAM image");
        std::ifstream expected(argv[2], std::ios::binary);
        if (!expected) throw std::runtime_error("Expected-state file missing");
        std::ofstream predictions(argv[3], std::ios::binary);
        auto start = std::chrono::steady_clock::now();
        Replay replay;
        replay.upload(image);
        unsigned episodes = 0;
        while (replay.episode(expected, episodes, predictions)) ++episodes;
        predictions.flush();
        if (!predictions) throw std::runtime_error("Prediction output failed");
        double seconds = std::chrono::duration<double>(std::chrono::steady_clock::now() - start).count();
        std::cout << "{\"episodes\":" << episodes << ",\"steps\":" << episodes * 73
                  << ",\"seconds\":" << seconds << ",\"exact_spikes\":true,\"exact_membranes\":true}\n";
    } catch (const std::exception& error) {
        std::cerr << error.what() << '\n';
        return 1;
    }
}
