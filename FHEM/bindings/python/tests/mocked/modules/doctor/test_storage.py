import pytest

from fhempy.lib.doctor import storage

GB = storage.GB
MB = storage.MB


@pytest.fixture
def system(tmp_path):
    (tmp_path / "proc" / "self").mkdir(parents=True)
    (tmp_path / "proc" / "self" / "mounts").write_text(
        "/dev/root / ext4 rw 0 0\n"
        "/dev/mmcblk0p1 /boot/firmware vfat rw 0 0\n"
        "/dev/loop0 /snap/x squashfs ro 0 0\n"
        "nas:/data /mnt/nas nfs4 rw 0 0\n"
        "/dev/sda1 /mnt/usb ext4 rw,noatime 0 0\n"
    )
    return tmp_path


def disk(mocker, sizes):
    mocker.patch.object(storage.sysinfo, "filesystem", lambda path: sizes.get(path))


def test_low_disks(mocker, system):
    root = str(system)
    assert storage.disk_paths(root, "/")[:2] == ["/", "/mnt/usb"]
    disk(mocker, {"/": (16 * GB, 15 * GB, 1 * GB), "/mnt/usb": (99, 0, 99)})
    assert storage.low_disks(root=root, cwd="/") == {"/": (16 * GB, 1 * GB)}
    # 5 % of a big disk are plenty
    disk(mocker, {"/": (2000 * GB, 1900 * GB, 100 * GB)})
    assert storage.low_disks(root=root, cwd="/") == {}
    # a little above the limit: stays low, doesn't become low
    disk(mocker, {"/": (16 * GB, 14 * GB, int(1.7 * GB))})
    assert storage.low_disks(root=root, cwd="/") == {}
    assert set(storage.low_disks({"/"}, root=root, cwd="/")) == {"/"}


def test_low_memory(system):
    meminfo = system / "proc" / "meminfo"
    meminfo.write_text("MemTotal: 1000000 kB\nMemAvailable: 50000 kB\n")
    assert storage.low_memory(root=str(system)) == (1000000 * 1024, 50000 * 1024)
    meminfo.write_text("MemTotal: 1000000 kB\nMemAvailable: 500000 kB\n")
    assert storage.low_memory(root=str(system)) is None


def test_biggest(tmp_path):
    (tmp_path / "log").mkdir()
    (tmp_path / "log" / "a.log").write_bytes(b"x" * 300000)
    (tmp_path / ".fhempy" / "timeline").mkdir(parents=True)
    (tmp_path / ".fhempy" / "timeline" / "db").write_bytes(b"x" * 900000)
    (tmp_path / "fhem.pl").write_text("x")
    names = [name for name, _ in storage.biggest_folders(str(tmp_path))]
    assert names[:2] == [".fhempy/timeline", "log"]


def test_biggest_processes(mocker):
    values = {1: ("a", 0, 5), 2: ("node", 0, 2 * MB), 3: ("b", 0, 7)}
    mocker.patch.object(storage.sysinfo, "processes", return_value=values)
    assert storage.biggest_processes() == [("node", 2 * MB), ("b", 7), ("a", 5)]


def test_watch(mocker):
    disks = mocker.patch.object(storage, "low_disks", return_value={})
    memory = mocker.patch.object(storage, "low_memory", return_value=None)
    mocker.patch.object(storage, "biggest_folders", return_value=[("log", 5 * GB)])
    mocker.patch.object(storage, "biggest_processes", return_value=[("node", GB)])
    clock = mocker.patch.object(storage.time, "monotonic", return_value=1000)
    watch = storage.Watch()
    assert watch.sample() is False and storage.findings(watch, "EN") == []
    disks.return_value = {"/": (16 * GB, 1 * GB)}
    assert watch.sample() is True
    assert watch.sample() is False
    (found,) = storage.findings(watch, "EN")
    assert found["title"] == "Storage runs low: only 1.0 GB left on /"
    assert found["level"] == "error" and "5.0 GB  log" in found["detail"]
    disks.return_value = {}
    # memory: a short peak is no news
    memory.return_value = (1 * GB, 50 * MB)
    assert watch.sample() is True
    assert watch.sample() is False
    assert storage.findings(watch, "DE") == []
    clock.return_value += storage.MEMORY_SECONDS
    assert watch.sample() is True
    (found,) = storage.findings(watch, "DE")
    assert found["id"] == "memory" and "nur noch 50 MB von 1.0 GB" in found["title"]
    memory.return_value = None
    assert watch.sample() is True and storage.findings(watch, "DE") == []
