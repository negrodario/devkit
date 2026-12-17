"""Install project Quadlets without adopting an unrelated existing unit directory."""

from pathlib import Path
import json
import subprocess
import sys


def install(destination):
    root = Path(__file__).resolve().parents[1]
    source = root / "deploy/quadlet"
    marker = destination / ".devkit-project"
    name = "dk-" + root.name
    present = subprocess.run(["podman", "pod", "exists", name], check=False).returncode
    if present not in (0, 1):
        raise SystemExit("Could not check for an existing pod")
    if present == 0:
        data = json.loads(subprocess.check_output(["podman", "pod", "inspect", name]))[
            0
        ]
        if (data.get("Labels") or {}).get("io.devkit.root") != str(root):
            raise SystemExit("Existing pod is not owned by this project")
    if destination.is_symlink():
        raise SystemExit("Refusing a symlinked unit directory")
    if destination.exists():
        if (
            marker.is_symlink()
            or not marker.is_file()
            or marker.read_text() != str(root) + "\n"
        ):
            raise SystemExit(
                "Unit directory belongs to another project; refusing overwrite"
            )
        allowed = {path.name for path in source.iterdir()} | {marker.name}
        if any(
            path.name not in allowed or path.is_symlink()
            for path in destination.iterdir()
        ):
            raise SystemExit("Unexpected unit-directory contents; review manually")
    else:
        destination.mkdir(parents=True)
        marker.write_text(str(root) + "\n")
    for path in source.iterdir():
        content = path.read_text()
        # Volume is a raw Quadlet string; the generator quotes it in ExecStart.
        content = (
            "\n".join(
                "Volume="
                + (
                    line.removeprefix("Volume=").replace(
                        "@PROJECT_ROOT@", str(root).replace("%", "%%")
                    )
                )
                if line.startswith("Volume=@PROJECT_ROOT@")
                else line
                for line in content.splitlines()
            )
            + "\n"
        )
        # Do not bake a user's home or Copier's rendering destination into templates.
        if path.suffix == ".container":
            env_file = str(root / ".env").replace("%", "%%")
            content = (
                "\n".join(
                    f'EnvironmentFile="{env_file}"'
                    if line.startswith("EnvironmentFile=")
                    else line
                    for line in content.splitlines()
                )
                + "\n"
            )
        if path.suffix == ".pod":
            content += (
                "Label="
                + json.dumps("io.devkit.root=" + str(root).replace("%", "%%"))
                + "\n"
            )
        target = destination / path.name
        target.write_text(content)
        target.chmod(0o644)


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] != "install":
        raise SystemExit("Usage: python3 scripts/units.py install DIRECTORY")
    install(Path(sys.argv[2]))
