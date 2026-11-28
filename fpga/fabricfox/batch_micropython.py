# SPDX-License-Identifier: Apache-2.0
# Extend the real-board SPI helpers with bounded batch replay and actual outputs.
def run_batch(chunk_id, cases):
    good = 0
    for case_id, frames_hex, expected_hex, query_hex, final_hex, label in cases:
        frames = bytes.fromhex(frames_hex)
        expected = bytes.fromhex(expected_hex)
        wr(0,8)
        wr(0,2)
        assert idle() & 4
        history = bytearray()
        for step, frame in enumerate(frames):
            wr(1,frame)
            wr(2,0)
            wr(0,1)
            assert idle() & 8
            actual = rd(8,8)
            assert actual == expected[step*8:step*8+8], ('spike',case_id,step)
            history.extend(actual)
            wr(0,8)
            if step==71:
                query = bytes(mem_read(1024+n) for n in range(128))
                assert query == bytes.fromhex(query_hex), ('query',case_id)
                wr(0,8)
        final = bytes(mem_read(1024+n) for n in range(128))
        assert final == bytes.fromhex(final_hex), ('final',case_id)
        wr(0,8)
        prediction = history[-1] >> 7
        good += prediction == label
        print('TALOS_BATCH_CASE',chunk_id,case_id,prediction,history.hex(),query.hex(),final.hex())
    print('TALOS_BATCH_CHUNK_OK',chunk_id,len(cases))
