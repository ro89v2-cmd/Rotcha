import paramiko
import sys
import os

HOST = "167.71.195.47"
USER = "root"
PASSWORD = "Rotcha2025!"
PUBKEY_PATH = os.path.expanduser("~/.ssh/id_ed25519.pub")

def run_cmd(ssh, cmd, show=True):
    stdin, stdout, stderr = ssh.exec_command(cmd)
    out = stdout.read().decode()
    err = stderr.read().decode()
    if show:
        if out.strip():
            print(out.strip())
        if err.strip():
            print("STDERR:", err.strip())
    return out.strip()

def main():
    ssh = paramiko.SSHClient()
    ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())

    print(f"Connecting to {HOST}...")
    ssh.connect(HOST, username=USER, password=PASSWORD, timeout=15, allow_agent=False, look_for_keys=False)
    print("Connected!")

    # Test
    run_cmd(ssh, "hostname && uname -r")

    # Add SSH key
    with open(PUBKEY_PATH) as f:
        pubkey = f.read().strip()

    run_cmd(ssh, "mkdir -p ~/.ssh && chmod 700 ~/.ssh")
    run_cmd(ssh, f'grep -q "rotcha-deploy" ~/.ssh/authorized_keys 2>/dev/null || echo "{pubkey}" >> ~/.ssh/authorized_keys')
    run_cmd(ssh, "chmod 600 ~/.ssh/authorized_keys")
    print("SSH key added!")

    ssh.close()

if __name__ == "__main__":
    main()
