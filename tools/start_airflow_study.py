import configparser
import json
import os
from pathlib import Path
import subprocess

project = Path(__file__).resolve().parents[1]
home = Path.home()
cli = home / ".local/share/economic-indicators/databricks-cli/1.26.0/databricks"
airflow = home / ".venvs/economic-indicators-airflow/bin/airflow"

config = configparser.ConfigParser()
config.read(home / ".databrickscfg")
host = config.get("ECONOMIC_INDICATORS", "host")

response = subprocess.run(
    [str(cli), "auth", "token", "--profile", "ECONOMIC_INDICATORS"],
    capture_output=True, text=True,
)
if response.returncode != 0:
    raise SystemExit("Renew the ECONOMIC_INDICATORS CLI login, then retry this launcher.")

access_token = json.loads(response.stdout)["access_token"]
env = os.environ.copy()
# Standalone starts its components with the bare "airflow" command.
# Supply its own bin directory even when this launcher uses application Python.
env["PATH"] = str(airflow.parent) + os.pathsep + env.get("PATH", "")
env["AIRFLOW_HOME"] = str(home / ".local/state/economic-indicators-airflow")
env["AIRFLOW__CORE__DAGS_FOLDER"] = str(project / "dags")
env["AIRFLOW__CORE__LOAD_EXAMPLES"] = "False"
env["AIRFLOW__CORE__EXECUTOR"] = "LocalExecutor"
env["AIRFLOW__API__HOST"] = "127.0.0.1"
env["AIRFLOW__API__PORT"] = "8080"
env["AIRFLOW_CONN_DATABRICKS_STUDY"] = json.dumps({
    "conn_type": "databricks",
    "host": host,
    "login": "",
    "password": access_token,
})

try:
    subprocess.run([str(airflow), "standalone"], env=env, check=True)
except KeyboardInterrupt:
    pass
