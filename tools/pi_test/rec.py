"""Records a command in a terminal of the given size and types the answers."""
import fcntl, json, os, pty, select, struct, sys, termios, time

out, cols, rows, limit = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), float(sys.argv[4])
command = sys.argv[5:]
inputs = json.loads(os.environ.get("INPUTS", "[]"))
pid, fd = pty.fork()
if pid == 0:
    time.sleep(0.5)
    os.environ["TERM"] = "xterm-256color"
    os.execvp(command[0], command)
fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack("HHHH", rows, cols, 0, 0))
start = time.time()
seen = b""
with open(out, "w") as log:
    while time.time() - start < limit:
        if not select.select([fd], [], [], 1)[0]:
            continue
        try:
            data = os.read(fd, 65536)
        except OSError:
            break
        if not data:
            break
        log.write(json.dumps([round(time.time() - start, 2), data.decode("latin1")]) + "\n")
        log.flush()
        seen = (seen + data)[-20000:]
        while inputs and inputs[0][0].encode() in seen:
            time.sleep(0.5)
            os.write(fd, inputs[0][1].encode())
            seen = b""
            inputs.pop(0)
    else:
        print("TIMEOUT")
        os.kill(pid, 15)
status = os.waitstatus_to_exitcode(os.waitpid(pid, 0)[1])
print("exit", status, "seconds", round(time.time() - start), "unanswered", inputs)
sys.exit(status)
