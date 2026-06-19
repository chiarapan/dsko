import numpy as np


def round_to_unit_cell(coords, decimals=6):
    """Round coordinates to unit cell with proper handling of edge cases"""
    # Round first
    rounded = np.around(coords, decimals=decimals)

    # Use fmod for better floating point handling than %
    result = np.fmod(rounded, 1.0)

    # Ensure negative results become positive (though shouldn't happen with your data)
    result = np.where(result < 0, result + 1.0, result)

    # Handle the 0.999999 -> 1.0 -> 0.0 case
    result = np.where(np.isclose(result, 1.0, atol=1e-10), 0.0, result)

    return result
