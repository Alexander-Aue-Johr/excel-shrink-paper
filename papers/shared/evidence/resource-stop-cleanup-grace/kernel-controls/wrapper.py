import subprocess, sys, time
from pathlib import Path
result = subprocess.run([sys.executable, sys.argv[1]])
assert result.returncode == 7
if sys.argv[2] == "clean":
    time.sleep(3)
    Path(sys.argv[3]).write_text("cleanup completed")
else:
    while True:
        time.sleep(1)
sys.exit(7)
