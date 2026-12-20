"""Inicia a demonstração local com mapa fictício e sem tracing externo."""
import os
from pathlib import Path
import subprocess
import sys

raiz = Path(__file__).resolve().parents[1]
env = {k: v for k, v in os.environ.items() if not k.upper().startswith(
    ("KUBEINSIGHT_", "LANGSMITH_", "LANGCHAIN_", "OPENAI_", "SUPABASE_"))}
env.update(PYTHONPATH=str(raiz / "src"), PYTHON_DOTENV_DISABLED="1", KUBEINSIGHT_MODE="demo",
           KUBEINSIGHT_AGENT="supervisor", LANGSMITH_TRACING="false", LANGSMITH_EVALUATION="false",
           KUBEINSIGHT_SERVICES='{"auth":"LicitaSoft.Auth","worker-email":"LicitaSoft.WorkerEmail"}',
           KUBEINSIGHT_ENVIRONMENTS='["Homolog"]', KUBEINSIGHT_CONTEXT="cluster-DUMMY",
           KUBEINSIGHT_NAMESPACE="demo", KUBEINSIGHT_NLI_LOCAL_ONLY="true", HF_HUB_OFFLINE="1")
if __name__ == "__main__":
    sys.exit(subprocess.call([sys.executable, "-m", "streamlit", "run", "app.py",
                              "--server.address=127.0.0.1", "--browser.gatherUsageStats=false"],
                             cwd=raiz, env=env))
