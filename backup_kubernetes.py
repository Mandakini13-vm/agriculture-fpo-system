
import base64
import sqlite3
import subprocess
from datetime import datetime
from pathlib import Path

BACKUP_DIR = Path("backups")
POD_SELECTOR = "app=agriculture-fpo"
DATABASE_PATH = "/data/agriculture.db"


def run_command(command):
    result = subprocess.run(
        command,
        capture_output=True,
        text=True,
        check=True
    )
    return result.stdout.strip()


def create_kubernetes_backup():
    print("Finding running Kubernetes pod...")

    pod = run_command([
    r"C:\Users\omkar\AppData\Local\Programs\DockerDesktop\resources\bin\kubectl.exe",
    "get", "pods",
    "-l", POD_SELECTOR,
    "--field-selector=status.phase=Running",
    "-o", "jsonpath={.items[0].metadata.name}"
])
    if not pod:
        raise RuntimeError("No running Agriculture FPO pod found!")

    print("Pod:", pod)

    remote_code = """
import sqlite3
import base64

source = sqlite3.connect('/data/agriculture.db')
destination = sqlite3.connect('/tmp/k8s_backup.db')

try:
    source.backup(destination)

    integrity = destination.execute(
        'PRAGMA integrity_check'
    ).fetchone()[0]

    if integrity != 'ok':
        raise RuntimeError('Backup integrity check failed!')

    destination.close()

    with open('/tmp/k8s_backup.db', 'rb') as file:
        print(base64.b64encode(file.read()).decode('ascii'))

finally:
    destination.close()
    source.close()
"""

    print("Creating backup from Kubernetes database...")

    encoded_backup = run_command([
        "kubectl", "exec", pod,
        "--", "python", "-c", remote_code
    ])

    if not encoded_backup:
        raise RuntimeError("Kubernetes returned an empty backup!")

    backup_data = base64.b64decode(
        encoded_backup,
        validate=True
    )

    BACKUP_DIR.mkdir(exist_ok=True)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_file = BACKUP_DIR / f"agriculture_k8s_{timestamp}.db"

    backup_file.write_bytes(backup_data)

    print("Checking downloaded backup...")

    connection = sqlite3.connect(str(backup_file))

    try:
        integrity = connection.execute(
            "PRAGMA integrity_check"
        ).fetchone()[0]

        if integrity != "ok":
            raise RuntimeError("Downloaded backup is corrupted!")

        farmers = connection.execute(
            "SELECT COUNT(*) FROM farmers"
        ).fetchone()[0]

    finally:
        connection.close()

    print("Kubernetes backup successful!")
    print("Backup file:", backup_file)
    print("File size:", backup_file.stat().st_size, "bytes")
    print("Database integrity:", integrity)
    print("Farmers stored:", farmers)


if __name__ == "__main__":
    create_kubernetes_backup()
