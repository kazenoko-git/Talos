"""Packed model for the Talos 2B external-SQI streaming engine."""
from .spiking_image import encode


def encode_stream_model(neurons):
    """Pack 64 rows of seven parameter bytes and eight edge bytes.

    The ASIC zeros local membrane state when a model is selected. The packed
    image contains model parameters and graph edges only.
    """
    if len(neurons) != 64:
        raise ValueError("Talos 2B streaming requires 64 neurons")
    image = encode(neurons, 8)

    rows = bytearray()
    for offset in range(0, 512, 8):
        parameter_bytes = image[512 + offset:520 + offset]
        gain, leak, mapping, external_gain = parameter_bytes[4:]
        fields = gain | (leak << 7) | (mapping << 10) | (external_gain << 16)
        rows.extend(parameter_bytes[:4])
        rows.extend(fields.to_bytes(3, "little"))
        rows.extend(image[offset:offset + 8])
    return bytes(rows)
