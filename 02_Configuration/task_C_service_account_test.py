# test_cases/02_Configuration/task_C_service_account_test.py

import subprocess
import pytest
import time

NAMESPACE = "app-security-ns"
SA_NAME = "reader-sa"
POD_NAME = "auth-pod"

# --- Pytest Fixtures für Argumente und Setup ---
def pytest_addoption(parser):
    parser.addoption("--user-yaml", action="store", help="Path to the user's YAML file")

@pytest.fixture
def user_yaml_path(request):
    return request.config.getoption("--user-yaml")

@pytest.fixture(scope="module", autouse=True)
def kubernetes_setup_and_teardown(user_yaml_path):
    """Führt Apply und Cleanup einmal pro Modul aus."""
    
    # SETUP: YAML anwenden
    result = subprocess.run(
        ["kubectl", "apply", "-f", user_yaml_path],
        capture_output=True, text=True, check=False, timeout=5
    )
    
    assert result.returncode == 0, (
        f"❌ [SCHWERWIEGENDER FEHLER]: YAML-Syntax oder Anwendung fehlgeschlagen.\n"
        f"   KUBECTL FEHLER: {result.stderr.strip()}"
    )
    time.sleep(3) # Wartezeit
    
    yield 

    # TEARDOWN: Aufräumen (Löscht den Namespace)
    subprocess.run(["kubectl", "delete", "namespace", NAMESPACE, "--ignore-not-found=true"], check=False)

# --- Testfunktionen (3 Mögliche Punkte) ---

def test_01_namespace_and_service_account_existence():
    """TEST 1/2: Namespace und ServiceAccount Existenz (1 Punkt)."""
    print("\n--- TEST: ServiceAccount Existenz (1 Punkt) ---")

    # 1. Namespace Existenz Check
    ns_check = subprocess.run(
        ["kubectl", "get", "namespace", NAMESPACE],
        capture_output=True, check=False
    )
    assert ns_check.returncode == 0, (
        "❌ [PRÜFUNG 1.1: NAMESPACE]: Namespace fehlt.\n"
        f"   PROBLEM: Der Namespace '{NAMESPACE}' konnte nicht gefunden werden."
    )
    print("✅ Bestanden: Namespace gefunden.")

    # 2. ServiceAccount Existenz Check
    sa_check = subprocess.run(
        ["kubectl", "get", "sa", SA_NAME, "-n", NAMESPACE],
        capture_output=True, check=False
    )
    assert sa_check.returncode == 0, (
        "❌ [PRÜFUNG 1.2: SERVICEACCOUNT]: ServiceAccount fehlt.\n"
        f"   PROBLEM: Der ServiceAccount '{SA_NAME}' im Namespace '{NAMESPACE}' wurde nicht gefunden."
    )
    print("✅ Bestanden: ServiceAccount gefunden.")


def test_02_pod_exists_and_uses_service_account():
    """TEST 2/2: Pod existiert und ServiceAccount zugewiesen (2 Punkte)."""
    print("\n--- TEST: Pod und SA-Zuordnung (2 Punkte) ---")
    
    # 1. Pod Existenz Check
    pod_check = subprocess.run(
        ["kubectl", "get", "pod", POD_NAME, "-n", NAMESPACE],
        capture_output=True, check=False
    )
    assert pod_check.returncode == 0, (
        "❌ [PRÜFUNG 2.1: POD EXISTENZ]: Pod fehlt.\n"
        f"   PROBLEM: Der Pod '{POD_NAME}' konnte nicht gefunden werden."
    )
    print("✅ Bestanden: Pod gefunden.")

    # 2. ServiceAccount Zuweisung Check
    sa_assigned = subprocess.run(
        ["kubectl", "get", "pod", POD_NAME, "-n", NAMESPACE, "-o", "jsonpath='{.spec.serviceAccountName}'"],
        capture_output=True, text=True, check=True
    ).stdout.strip()
    
    assert sa_assigned == f"'{SA_NAME}'", (
        f"❌ [PRÜFUNG 2.2: SA ZUWEISUNG]: Pod nutzt falschen ServiceAccount.\n"
        f"   PROBLEM: Der Pod muss `serviceAccountName: {SA_NAME}` explizit definieren. Gefunden: {sa_assigned.strip('\'')}"
    )
    print("✅ Bestanden: Pod verwendet den korrekten ServiceAccount.")
