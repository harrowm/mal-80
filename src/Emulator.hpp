#pragma once
#include "system/Bus.hpp"
#include "cpu/z80.hpp"
#include "video/Display.hpp"
#include "SoftwareLoader.hpp"
#include "KeyInjector.hpp"
#include "Debugger.hpp"
#include "Sound.hpp"
#include <chrono>
#include <cstring>

enum class SpeedMode { NORMAL, TURBO };

// Top-level emulator.  Owns the Bus, CPU, Display and all subsystems.
// Call init() once, then run() to enter the main loop.
class Emulator {
public:
    Emulator();
    bool init(int argc, char* argv[]);
    void run();

private:
    // Member declaration order matters: bus_ must precede cpu_ so that
    // bus_ is fully constructed before cpu_(bus_) runs.
    Bus     bus_;
    Z80     cpu_;
    Display display_;

    SoftwareLoader loader_;
    KeyInjector    injector_;
    Debugger       debugger_;
    Sound          sound_;

    uint8_t keyboard_matrix_[8]{};

    SpeedMode user_speed_         = SpeedMode::NORMAL;
    SpeedMode cur_speed_          = SpeedMode::NORMAL;
    int       turbo_render_count_ = 0;
    std::chrono::steady_clock::time_point frame_start_;
    uint64_t  total_ticks_        = 0;

    CassetteState prev_cas_state_  = CassetteState::IDLE;
    SpeedMode     prev_speed_      = SpeedMode::NORMAL;
    std::string   prev_disk0_name_;
    uint16_t      prev_pc_         = 0;
    bool          ldos_date_injected_ = false;
    bool          auto_ldos_date_     = false;

    // LDOS @INKEY intercept state
    // prev_kbd_matrix_ tracks the last-seen matrix for debounce: we only
    // return a key on the transition from "not pressed" → "pressed".
    uint8_t prev_kbd_matrix_[8]{};

    // Scan keyboard_matrix_ and return the first ASCII key that just went
    // down (newly pressed since prev_kbd_matrix_).  Returns 0 if none.
    uint8_t scan_kbd_for_new_ascii();

    void step_frame(uint64_t t_budget);
    void deliver_interrupt(uint64_t& frame_ts);
    void update_title();
    void pace_frame();
};
