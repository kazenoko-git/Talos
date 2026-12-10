"""Reprogrammable Talos 3 protocol firmware demos compiled to SNN graphs."""

from .compiler import (
    ACT_PROTO_DONE,
    ACT_PROTO_ERR,
    ACT_RX_COMMIT,
    ACT_RX_SHIFT,
    ACT_SLOT0_CLR,
    ACT_SLOT0_SET,
    ACT_SLOT1_CLR,
    ACT_SLOT1_SET,
    ACT_SLOT2_CLR,
    ACT_SLOT2_SET,
    ACT_SLOT3_CLR,
    ACT_SLOT3_SET,
    ACT_T0_ARM,
    ACT_T0_STOP,
    ACT_TX_SHIFT,
    EV_PIN0,
    EV_PROTO_GO,
    EV_TX_ACTIVE,
    EV_TX_BIT,
    IoConfig,
    NeuronSpec,
    Talos3Program,
)


def _gate(threshold=1, bias=0, leak_shift=1, channel=0, input_code=0, input_gain=0, gain=1):
    return NeuronSpec(
        threshold=threshold,
        bias=bias,
        gain=gain,
        leak_shift=leak_shift,
        channel=channel,
        input_code=input_code,
        input_gain=input_gain,
    )


def build_uart_rx_demo(bit_cycles: int = 100) -> Talos3Program:
    """UART 8N1 receiver on ui_in[3]: half-bit start check, glitch reject, stop check."""
    prog = Talos3Program(last_row=31)
    half_phase = max(4, (bit_cycles // 2) - 2)
    prog.io = IoConfig(
        io_enable=True,
        step_on_t0=True,
        msb_first=False,
        rx_sample_idx=0,
        t0_period=bit_cycles,
        t0_phase=half_phase,
        samples=[(0, False), (0, False), (0, False), (0, False)],
        edges=[(0, 2), (0, 0), (0, 0), (0, 0)],
        arm_t0_on_edge=0b0001,
    )

    n_frame = prog.alloc(
        3,
        _gate(threshold=1, bias=1, channel=EV_PIN0, input_code=2, input_gain=1),
        name="rx_frame",
    )
    n_hold = prog.alloc(3, _gate(threshold=1), name="rx_hold")
    n_cnt = prog.alloc(3, _gate(threshold=8, leak_shift=0), name="rx_cnt")

    prog.reserve(ACT_T0_STOP, _gate(threshold=1, gain=1, channel=EV_PIN0, input_code=1, input_gain=1))
    prog.reserve(ACT_RX_SHIFT, _gate(threshold=1))
    prog.reserve(ACT_RX_COMMIT, _gate(threshold=2, gain=1, channel=EV_PIN0, input_code=1, input_gain=1))
    prog.reserve(ACT_PROTO_DONE, _gate(threshold=2, gain=1, channel=EV_PIN0, input_code=1, input_gain=1))
    prog.reserve(ACT_PROTO_ERR, _gate(threshold=2, gain=2, channel=EV_PIN0, input_code=2, input_gain=1))

    prog.connect(n_frame, n_frame, -1)
    prog.connect(n_hold, n_frame, -1)

    prog.connect(n_frame, n_hold, +1)
    prog.connect(n_hold, n_hold, +1)
    prog.connect(n_cnt, n_hold, -1)

    prog.connect(n_frame, ACT_RX_SHIFT, +1)
    prog.connect(n_hold, ACT_RX_SHIFT, +1)
    prog.connect(n_cnt, ACT_RX_SHIFT, -1)

    prog.connect(n_frame, n_cnt, +1)
    prog.connect(n_hold, n_cnt, +1)
    prog.connect(n_cnt, n_cnt, -1)

    prog.connect(n_frame, ACT_T0_STOP, -1)
    prog.connect(n_hold, ACT_T0_STOP, -1)
    prog.connect(n_cnt, ACT_T0_STOP, +1)
    prog.connect(n_cnt, ACT_T0_STOP, +1)

    prog.connect(n_cnt, ACT_RX_COMMIT, +1)
    prog.connect(n_cnt, ACT_PROTO_DONE, +1)
    prog.connect(n_cnt, ACT_PROTO_ERR, +1)
    return prog


def build_uart_tx_demo(bit_cycles: int = 100) -> Talos3Program:
    """UART 8N1 transmitter on uo_out[3] with Timer-0 aligned zero-jitter edges."""
    prog = Talos3Program(last_row=31)
    prog.io = IoConfig(
        io_enable=True,
        step_on_t0=True,
        msb_first=False,
        t0_period=bit_cycles,
        t0_phase=4,
        slots=[(0, True), (0, True), (7, False), (7, False)],
        pin_init=0b0000001,
    )

    # Stays 1 automatically whenever proto_go == 1 (blocks Step 0 re-triggering).
    n_run = prog.alloc(3, _gate(threshold=1, channel=EV_PROTO_GO, input_code=1, input_gain=1), name="tx_run")
    n_arm = prog.alloc(3, _gate(threshold=1, channel=EV_PROTO_GO, input_code=1, input_gain=1), name="tx_arm")
    n_data = prog.alloc(3, _gate(threshold=2, channel=EV_TX_ACTIVE, input_code=1, input_gain=1), name="tx_data")
    n_stop_hold = prog.alloc(3, _gate(threshold=2, gain=2, channel=EV_TX_ACTIVE, input_code=2, input_gain=1), name="tx_stop_hold")
    n_stop_end = prog.alloc(3, _gate(threshold=1), name="tx_stop_end")

    prog.reserve(ACT_T0_ARM, _gate(threshold=1, channel=EV_PROTO_GO, input_code=1, input_gain=1))
    prog.connect(n_run, ACT_T0_ARM, -1)
    prog.reserve(ACT_SLOT1_CLR, _gate(threshold=1, channel=EV_PROTO_GO, input_code=1, input_gain=1))
    prog.connect(n_run, ACT_SLOT1_CLR, -1)

    prog.reserve(ACT_SLOT0_SET, _gate(threshold=2, channel=EV_TX_BIT, input_code=1, input_gain=1))
    prog.reserve(ACT_SLOT0_CLR, _gate(threshold=2, gain=2, channel=EV_TX_BIT, input_code=2, input_gain=1))
    prog.reserve(ACT_SLOT1_SET, _gate(threshold=2, gain=2, channel=EV_TX_ACTIVE, input_code=2, input_gain=1))
    prog.reserve(ACT_TX_SHIFT, _gate(threshold=2, channel=EV_TX_ACTIVE, input_code=1, input_gain=1))
    prog.reserve(ACT_T0_STOP, _gate(threshold=1))
    prog.reserve(ACT_PROTO_DONE, _gate(threshold=1))

    # Step 0 fires n_arm -> Tick #1 (Start bit active) drives D0 and loops into n_data!
    prog.connect(n_run, n_arm, -1)
    prog.connect(n_arm, n_data, +1)
    prog.connect(n_arm, ACT_SLOT0_SET, +1)
    prog.connect(n_arm, ACT_SLOT0_CLR, +1)
    prog.connect(n_arm, ACT_TX_SHIFT, +1)

    # Ticks #2..#8: drive D1..D7, then Tick #9 prepares STOP bit via slot1 SET.
    prog.connect(n_data, n_data, +1)
    prog.connect(n_data, ACT_SLOT0_SET, +1)
    prog.connect(n_data, ACT_SLOT0_CLR, +1)
    prog.connect(n_data, ACT_TX_SHIFT, +1)
    prog.connect(n_data, ACT_SLOT1_SET, +1)
    prog.connect(n_data, n_stop_hold, +1)

    # Tick #10 (STOP bit active on pin) -> Tick #11 (done).
    prog.connect(n_stop_hold, n_stop_end, +1)
    prog.connect(n_stop_end, ACT_T0_STOP, +1)
    prog.connect(n_stop_end, ACT_PROTO_DONE, +1)
    prog.connect(n_stop_end, n_run, -1)
    return prog


def build_spi_master_demo(half_period: int = 60) -> Talos3Program:
    """SPI Mode-0 controller: CS_n=uo[3], SCK=uo[4], MOSI=uo[5], MISO=ui[3]."""
    prog = Talos3Program(last_row=31)
    prog.io = IoConfig(
        io_enable=True,
        step_on_t0=True,
        msb_first=True,
        rx_sample_idx=0,
        t0_period=half_period,
        t0_phase=4,
        slots=[(0, True), (1, True), (2, True), (2, True)],
        pin_init=0b0000001,
        samples=[(0, False), (0, False), (0, False), (0, False)],
    )

    n_run = prog.alloc(3, _gate(threshold=1, channel=EV_PROTO_GO, input_code=1, input_gain=1), name="spi_run")
    n_arm = prog.alloc(3, _gate(threshold=1, channel=EV_PROTO_GO, input_code=1, input_gain=1), name="spi_arm")
    n_rise = prog.alloc(3, _gate(threshold=2, channel=EV_TX_ACTIVE, input_code=1, input_gain=1), name="spi_rise")
    n_fall = prog.alloc(3, _gate(threshold=1), name="spi_fall")
    n_post_fall = prog.alloc(3, _gate(threshold=1), name="spi_post_fall")
    n_done = prog.alloc(3, _gate(threshold=2, gain=2, channel=EV_TX_ACTIVE, input_code=2, input_gain=1), name="spi_done")

    prog.reserve(ACT_T0_ARM, _gate(threshold=1, channel=EV_PROTO_GO, input_code=1, input_gain=1))
    prog.connect(n_run, ACT_T0_ARM, -1)
    prog.reserve(ACT_SLOT0_CLR, _gate(threshold=1, channel=EV_PROTO_GO, input_code=1, input_gain=1))
    prog.connect(n_run, ACT_SLOT0_CLR, -1)

    prog.reserve(ACT_SLOT2_SET, _gate(threshold=2, channel=EV_TX_BIT, input_code=1, input_gain=1))
    prog.reserve(ACT_SLOT2_CLR, _gate(threshold=2, gain=2, channel=EV_TX_BIT, input_code=2, input_gain=1))
    prog.reserve(ACT_SLOT1_SET, _gate(threshold=1))
    prog.reserve(ACT_SLOT1_CLR, _gate(threshold=1))
    prog.reserve(ACT_RX_SHIFT, _gate(threshold=1))
    prog.reserve(ACT_TX_SHIFT, _gate(threshold=1))
    prog.reserve(ACT_SLOT0_SET, _gate(threshold=2, gain=2, channel=EV_TX_ACTIVE, input_code=2, input_gain=1))
    prog.reserve(ACT_SLOT3_CLR, _gate(threshold=2, gain=2, channel=EV_TX_ACTIVE, input_code=2, input_gain=1))
    prog.reserve(ACT_RX_COMMIT, _gate(threshold=2, gain=2, channel=EV_TX_ACTIVE, input_code=2, input_gain=1))
    prog.reserve(ACT_T0_STOP, _gate(threshold=1))
    prog.reserve(ACT_PROTO_DONE, _gate(threshold=1))

    # Step 0: assert CS_n=0, arm T0 -> Tick #1 sets Bit 7 MOSI and schedules SCK<=1!
    prog.connect(n_run, n_arm, -1)
    prog.connect(n_arm, ACT_SLOT2_SET, +1)
    prog.connect(n_arm, ACT_SLOT2_CLR, +1)
    prog.connect(n_arm, n_rise, +1)

    # SCK rising edge prep.
    prog.connect(n_rise, ACT_SLOT1_SET, +1)
    prog.connect(n_rise, n_fall, +1)

    # MISO sampled at SCK=1 tick -> shift RX & TX, lower SCK<=0.
    prog.connect(n_fall, ACT_RX_SHIFT, +1)
    prog.connect(n_fall, ACT_TX_SHIFT, +1)
    prog.connect(n_fall, ACT_SLOT1_CLR, +1)
    prog.connect(n_fall, n_post_fall, +1)

    # SCK=0 tick: if tx_active==1 present next MOSI & rise; else deassert CS_n & commit RX.
    prog.connect(n_post_fall, ACT_SLOT2_SET, +1)
    prog.connect(n_post_fall, ACT_SLOT2_CLR, +1)
    prog.connect(n_post_fall, n_rise, +1)
    prog.connect(n_post_fall, ACT_SLOT0_SET, +1)
    prog.connect(n_post_fall, ACT_SLOT3_CLR, +1)
    prog.connect(n_post_fall, ACT_RX_COMMIT, +1)
    prog.connect(n_post_fall, n_done, +1)

    prog.connect(n_done, ACT_T0_STOP, +1)
    prog.connect(n_done, ACT_PROTO_DONE, +1)
    prog.connect(n_done, n_run, -1)
    return prog


def build_i2c_controller_demo(half_period: int = 60) -> Talos3Program:
    """Open-drain I2C controller on uio[6]=SCL, uio[7]=SDA (START+SLA+ACK+DATA+ACK+STOP)."""
    prog = Talos3Program(last_row=31)
    prog.io = IoConfig(
        io_enable=True,
        step_on_t0=True,
        msb_first=True,
        t0_period=half_period,
        t0_phase=4,
        slots=[(5, True), (6, True), (6, True), (6, True)],
        pin_init=0b1100000,
        od_mask=0b11,
        samples=[(6, False), (0, False), (0, False), (0, False)],
    )

    n_run = prog.alloc(3, _gate(threshold=1, channel=EV_PROTO_GO, input_code=1, input_gain=1), name="i2c_run")
    n_arm = prog.alloc(3, _gate(threshold=1, channel=EV_PROTO_GO, input_code=1, input_gain=1), name="i2c_arm")
    n_bit_setup = prog.alloc(3, _gate(threshold=1), name="i2c_bit_setup")
    n_bit_rise = prog.alloc(3, _gate(threshold=2, channel=EV_TX_ACTIVE, input_code=1, input_gain=1), name="i2c_bit_rise")
    n_bit_fall = prog.alloc(3, _gate(threshold=1), name="i2c_bit_fall")
    n_post_bit = prog.alloc(3, _gate(threshold=1), name="i2c_post_bit")
    n_ack_rise = prog.alloc(3, _gate(threshold=2, gain=2, channel=EV_TX_ACTIVE, input_code=2, input_gain=1), name="i2c_ack_rise")
    n_ack_fall = prog.alloc(3, _gate(threshold=1), name="i2c_ack_fall")
    n_ack_eval = prog.alloc(3, _gate(threshold=1), name="i2c_ack_eval")
    n_ack1_go = prog.alloc(3, _gate(threshold=2, gain=1, channel=EV_PIN0, input_code=2, input_gain=1), name="i2c_ack1_go")
    n_ack2_go = prog.alloc(3, _gate(threshold=2, gain=1, channel=EV_PIN0, input_code=2, input_gain=1), name="i2c_ack2_go")
    n_nack_go = prog.alloc(3, _gate(threshold=2, channel=EV_PIN0, input_code=1, input_gain=1), name="i2c_nack_go")
    n_stop_prep = prog.alloc(3, _gate(threshold=1), name="i2c_stop_prep")
    n_stop_rise = prog.alloc(3, _gate(threshold=1), name="i2c_stop_rise")
    n_stop_sda = prog.alloc(3, _gate(threshold=1), name="i2c_stop_sda")
    n_done = prog.alloc(3, _gate(threshold=1), name="i2c_done")
    n_byte2 = prog.alloc(0, _gate(threshold=2, channel=EV_PROTO_GO, input_code=1, input_gain=1), name="i2c_byte2_flag")

    for aid in (
        ACT_SLOT0_CLR,
        ACT_SLOT0_SET,
        ACT_SLOT1_CLR,
        ACT_SLOT1_SET,
        ACT_SLOT2_CLR,
        ACT_SLOT2_SET,
        ACT_SLOT3_CLR,
        ACT_SLOT3_SET,
        ACT_T0_ARM,
        ACT_T0_STOP,
        ACT_TX_SHIFT,
        ACT_PROTO_DONE,
        ACT_PROTO_ERR,
    ):
        prog.reserve(aid, _gate(threshold=1))

    # Step 0: START condition (SDA <= 0 while SCL == 1) + arm T0
    prog.neurons[ACT_T0_ARM] = _gate(threshold=1, channel=EV_PROTO_GO, input_code=1, input_gain=1)
    prog.connect(n_run, ACT_T0_ARM, -1)
    prog.neurons[ACT_SLOT2_CLR] = _gate(threshold=1, channel=EV_PROTO_GO, input_code=1, input_gain=1)
    prog.connect(n_run, ACT_SLOT2_CLR, -1)

    # Tick #1 (START active: SDA=0, SCL=1): drive SCL <= 0 and enter bit_setup
    prog.connect(n_run, n_arm, -1)
    prog.connect(n_arm, ACT_SLOT0_CLR, +1)
    prog.connect(n_arm, n_bit_setup, +1)

    # Bit setup (SCL=0): drive SDA = tx_bit (slot 1), move unconditionally to n_bit_rise
    prog.neurons[ACT_SLOT1_SET] = _gate(threshold=2, channel=EV_TX_BIT, input_code=1, input_gain=1)
    prog.neurons[ACT_SLOT1_CLR] = _gate(threshold=2, gain=2, channel=EV_TX_BIT, input_code=2, input_gain=1)
    prog.connect(n_bit_setup, ACT_SLOT1_SET, +1)
    prog.connect(n_bit_setup, ACT_SLOT1_CLR, +1)
    prog.connect(n_bit_setup, n_bit_rise, +1)
    prog.connect(n_bit_setup, n_bit_rise, +1)

    prog.connect(n_bit_rise, ACT_SLOT0_SET, +1)
    prog.connect(n_bit_rise, ACT_TX_SHIFT, +1)
    prog.connect(n_bit_rise, n_bit_fall, +1)

    prog.connect(n_bit_fall, ACT_SLOT0_CLR, +1)
    prog.connect(n_bit_fall, n_post_bit, +1)

    prog.connect(n_post_bit, ACT_SLOT1_SET, +1)
    prog.connect(n_post_bit, ACT_SLOT1_CLR, +1)
    prog.connect(n_post_bit, n_bit_rise, +1)
    prog.neurons[ACT_SLOT2_SET] = _gate(threshold=2, gain=2, channel=EV_TX_ACTIVE, input_code=2, input_gain=1)
    prog.connect(n_post_bit, ACT_SLOT2_SET, +1)
    prog.connect(n_post_bit, n_ack_rise, +1)

    prog.connect(n_ack_rise, ACT_SLOT0_SET, +1)
    prog.connect(n_ack_rise, ACT_TX_SHIFT, +1)
    prog.connect(n_ack_rise, n_ack_fall, +1)

    prog.connect(n_ack_fall, ACT_SLOT0_CLR, +1)
    prog.connect(n_ack_fall, n_ack_eval, +1)

    # Hold byte2 flag throughout the transaction while proto_go (n_run) stays 1
    prog.connect(n_byte2, n_byte2, +1)

    prog.connect(n_ack_eval, n_ack1_go, +1)
    prog.connect(n_ack_eval, n_ack1_go, +1)
    prog.connect(n_byte2, n_ack1_go, -1)

    prog.connect(n_ack_eval, n_ack2_go, +1)
    prog.connect(n_byte2, n_ack2_go, +1)

    prog.connect(n_ack_eval, n_nack_go, +1)

    # Byte 1 ACKed: directly set SDA = Bit 7 of Byte 2? Wait: go to n_bit_setup (SCL stays 0 safely)
    prog.connect(n_ack1_go, n_bit_setup, +1)
    prog.connect(n_ack1_go, n_byte2, +1)
    prog.connect(n_ack1_go, n_byte2, +1)

    prog.connect(n_ack2_go, n_stop_prep, +1)

    prog.connect(n_nack_go, ACT_PROTO_ERR, +1)
    prog.connect(n_nack_go, n_stop_prep, +1)

    prog.connect(n_stop_prep, ACT_SLOT3_CLR, +1)
    prog.connect(n_stop_prep, n_stop_rise, +1)
    prog.connect(n_done, n_byte2, -1)

    prog.connect(n_stop_rise, ACT_SLOT0_SET, +1)
    prog.connect(n_stop_rise, n_stop_sda, +1)

    prog.connect(n_stop_sda, ACT_SLOT3_SET, +1)
    prog.connect(n_stop_sda, n_done, +1)

    prog.connect(n_done, ACT_T0_STOP, +1)
    prog.connect(n_done, ACT_PROTO_DONE, +1)
    prog.connect(n_done, n_run, -1)
    return prog
