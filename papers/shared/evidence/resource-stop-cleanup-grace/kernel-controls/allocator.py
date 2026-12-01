import sys
try:
    data = bytearray(1024**3)
except MemoryError:
    sys.exit(7)
sys.exit(0)
