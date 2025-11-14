import os
import subprocess
import shutil
import random
import time
import json
from pathlib import Path

# Externe Bibliotheken für UI und Testing
from rich.console import Console
from rich.panel import Panel
from rich.text import Text
from rich.progress import Progress, SpinnerColumn, TextColumn
import questionary

# --- Globale Konfiguration ---
BASE_DIR = Path(__file__).parent
TASK_DIR = BASE_DIR / "tasks"
TEST_CASES_DIR = BASE_DIR / "test_cases"
WORKSPACE_BASE = Path.home() / "ckad_sim_workspace"
CONSOLE = Console()

# --- Utility-Funktionen ---

def check_minikube():
    """Prüft, ob Minikube läuft und gibt den Status zurück."""
    CONSOLE.print(f"[bold yellow]Checking Minikube Status... ⚙️[/bold yellow]")
    
    if not (shutil.which("minikube") and shutil.which("kubectl")):
        CONSOLE.print("[bold red]❌ ERROR:[/bold red] 'minikube' or 'kubectl' command not found. Please install them.")
        return False

    try:
        # Prüfen, ob Minikube läuft
        result = subprocess.run(["minikube", "status", "-f", "{{.Host}}"], capture_output=True, text=True, check=True, timeout=10)
        status = result.stdout.strip()
        if status == "Running":
            CONSOLE.print("[bold green]✅ SUCCESS:[/bold green] Minikube is Running!")
            return True
        else:
            CONSOLE.print(f"[bold red]⚠️ WARNING:[/bold red] Minikube Host Status is '{status}'. Attempting to start...")
            subprocess.run(["minikube", "start"], check=True)
            CONSOLE.print("[bold green]✅ SUCCESS:[/bold green] Minikube started successfully!")
            return True
            
    except subprocess.CalledProcessError as e:
        CONSOLE.print(f"[bold red]❌ ERROR:[/bold red] Minikube check failed. Details: {e.stderr.strip()}")
        return False
    except subprocess.TimeoutExpired:
        CONSOLE.print("[bold red]❌ ERROR:[/bold red] Minikube status check timed out.")
        return False

def get_available_tasks():
    """Sammelt alle Task-Verzeichnisse, die eine task.txt enthalten."""
    tasks = []
    for category in TASK_DIR.iterdir():
        if category.is_dir():
            for task in category.iterdir():
                if task.is_dir() and (task / "task.txt").exists():
                    tasks.append(task.relative_to(TASK_DIR))
    return tasks

def setup_workspace(task_list: list):
    """Erstellt den Workspace, kopiert die Tasks und speichert die task_map."""
    
    timestamp = time.strftime("%Y%m%d_%H%M%S")
    workspace_name = f"ckad_run_{timestamp}"
    WORKSPACE_PATH = WORKSPACE_BASE / workspace_name
    
    CONSOLE.print(f"\n[bold magenta]Setting up your Exam Environment... 🛠️[/bold magenta]")
    CONSOLE.print(f"Creating workspace at: [cyan]{WORKSPACE_PATH}[/cyan]")
    
    try:
        WORKSPACE_PATH.mkdir(parents=True, exist_ok=True)
    except Exception as e:
        CONSOLE.print(f"[bold red]❌ ERROR:[/bold red] Could not create workspace directory: {e}")
        return None

    task_map = {} 

    for i, task_rel_path in enumerate(task_list, 1):
        task_source = TASK_DIR / task_rel_path
        task_dest = WORKSPACE_PATH / f"task-{i:02d}" 

        task_dest.mkdir()
        shutil.copy(task_source / "task.txt", task_dest / "task.txt")
        
        setup_file = task_source / "setup.yaml"
        if setup_file.exists():
            CONSOLE.print(f"[yellow]  -> Running setup for Task {i:02d} ({task_rel_path.name})...[/yellow]")
            subprocess.run(["kubectl", "apply", "-f", str(setup_file)], check=False, stdout=subprocess.DEVNULL)
        
        (task_dest / "solution.yaml").touch()
        task_map[f"task-{i:02d}"] = str(task_rel_path) 
        
    with open(WORKSPACE_PATH / "task_map.json", "w") as f:
        json.dump(task_map, f, indent=4)

    CONSOLE.print("[bold green]✅ Setup complete! You are now in your workspace.[/bold green]")
    CONSOLE.print("[bold blue]Start working in: [/bold blue][cyan]cd {}/task-01[/cyan]".format(WORKSPACE_PATH))
    # NEUER HINWEIS: Jetzt immer vom Projekt-Root aus bewerten
    CONSOLE.print("[bold blue]When done, return to the project root and run: [/bold blue][bold yellow]python3 simulator.py evaluate[/bold yellow]")

    return WORKSPACE_PATH

# --- Bewertungsfunktionen ---

def evaluate_tasks(workspace_path: Path):
    """Führt eine echte Bewertung durch, indem die entsprechenden Test-Skripte aufgerufen werden."""
    
    try:
        with open(workspace_path / "task_map.json", "r") as f:
            task_map = json.load(f)
    except FileNotFoundError:
        CONSOLE.print("[bold red]❌ ERROR:[/bold red] task_map.json not found. Dies ist kein gültiger Workspace-Ordner.")
        return

    CONSOLE.print(f"\n[bold magenta]INITIATING EXAM VALIDATION SEQUENCE for {workspace_path.name}...[/bold magenta] 🤖")
    time.sleep(1)

    with Progress(
        SpinnerColumn("dots"),
        TextColumn("[progress.description]{task.description}"),
        transient=True
    ) as progress:
        
        overall_score = 0
        total_tasks = len(task_map)
        
        for task_number, task_rel_path_str in task_map.items():
            
            task_path = Path(task_rel_path_str)
            test_file_name = f"{task_path.name}_test.py"
            test_path = TEST_CASES_DIR / task_path.parent / test_file_name
            
            user_yaml_path = workspace_path / task_number / "solution.yaml" 
            
            task = progress.add_task(f"[cyan]Validating {task_number}:[/cyan] [bold white]{task_path.name}[/bold white]...", total=100)
            
            if not test_path.exists():
                CONSOLE.print(f"[{task_number}] [bold yellow]⚠️ SKIP[/bold yellow] - No test case found at [yellow]{test_path.relative_to(BASE_DIR)}[/yellow]")
                continue
                
            for i in range(100):
                time.sleep(0.01 + random.random() * 0.03) 
                progress.update(task, advance=1)
                
            
            # --- Hier wird der tatsächliche Pytest ausgeführt ---
            try:
                result = subprocess.run(
                    [
                        "pytest", 
                        str(test_path), 
                        "--user-yaml", str(user_yaml_path), 
                        "--task-dir", str(workspace_path / task_number)
                    ], 
                    capture_output=True, 
                    text=True, 
                    timeout=30 
                )
                
                is_correct = result.returncode == 0
                
            except subprocess.TimeoutExpired:
                 CONSOLE.print(f"[{task_number}] [bold red blink]❌ FAIL[/bold red blink] - Testlauf wegen Timeout abgebrochen.")
                 is_correct = False
            except Exception as e:
                CONSOLE.print(f"[{task_number}] [bold red blink]❌ ERROR[/bold red blink] - Fehler beim Test-Aufruf: {e}")
                is_correct = False


            if is_correct:
                CONSOLE.print(f"[{task_number}] [bold green]✅ PASS[/bold green] - {task_path.name}")
                overall_score += 1
            else:
                CONSOLE.print(f"[{task_number}] [bold red blink]❌ FAIL[/bold red blink] - {task_path.name}")
                error_output = result.stderr.strip().split('\n') if 'result' in locals() else [""]
                CONSOLE.print(f"  [bold yellow]Hint:[/bold yellow] Check kubectl output or test log for details.") 

    # --- Endergebnis ---
    CONSOLE.print("\n" + "="*50)
    score_text = f"FINAL SCORE: {overall_score}/{total_tasks} Tasks Correct ({overall_score/total_tasks*100:.2f}%)"
    result_style = "bold white on green" if overall_score / total_tasks >= 0.66 else "bold white on red"
    
    CONSOLE.print(Panel(
        Text(score_text, justify="center", style=result_style),
        title="[bold yellow]--- EVALUATION COMPLETE ---[/bold yellow]",
        border_style="yellow"
    ))
    CONSOLE.print("="*50 + "\n")

# --- Menü- und Modusfunktionen ---

def start_exam_mode():
    """Startet den Prüfungsmodus."""
    all_tasks = get_available_tasks()
    if len(all_tasks) == 0:
        CONSOLE.print("[bold red]❌ ERROR:[/bold red] No tasks found in the 'tasks/' directory!")
        return
        
    num_tasks = min(10, len(all_tasks))
    selected_tasks = random.sample(all_tasks, num_tasks)
    setup_workspace(selected_tasks)
    
def start_practice_mode():
    """Startet den Übungsmodus (Auswahl einer einzelnen Aufgabe)."""
    all_tasks = get_available_tasks()
    
    if len(all_tasks) == 0:
        CONSOLE.print("[bold red]❌ ERROR:[/bold red] No tasks found in the 'tasks/' directory!")
        return

    task_choices = [str(t) for t in all_tasks]
    
    selected_task_str = questionary.select(
        "Wähle eine Aufgabe zum Üben:",
        choices=task_choices
    ).ask()
    
    if selected_task_str:
        selected_task = Path(selected_task_str)
        setup_workspace([selected_task])

def main_menu():
    """Zeigt das Hauptmenü an und wählt den Modus."""
    
    CONSOLE.print(Panel(
        Text("✨ CKAD EXAM SIMULATOR ✨", justify="center", style="bold magenta"),
        title="[bold cyan]Welcome to the K8s Challenge Terminal[/bold cyan]",
        border_style="cyan"
    ))

    if not check_minikube():
        CONSOLE.print("\n[bold red]Cannot continue without a running Minikube cluster. Exiting.[/bold red] 🛑")
        return

    mode = questionary.select(
        "Wähle deinen Modus:",
        choices=[
            "📝 Exam Mode (10 Random Tasks)",
            "🏋️ Just Practice (Select Specific Task)",
            "🚪 Exit"
        ]
    ).ask()

    if mode and mode.startswith("📝 Exam Mode"):
        start_exam_mode()
    elif mode and mode.startswith("🏋️ Just Practice"):
        start_practice_mode()
    elif mode and mode.startswith("🚪 Exit"):
        CONSOLE.print("[bold yellow]Goodbye! Keep practicing! 👋[/bold yellow]")
        return
    elif mode is None:
        CONSOLE.print("[bold yellow]Operation cancelled. Bye! 👋[/bold yellow]")


# --- NEUE PFADSUCH-FUNKTION ---

def find_latest_workspace_root():
    """Sucht nach dem aktuellsten (zuletzt geänderten) Workspace-Ordner unter WORKSPACE_BASE."""
    if not WORKSPACE_BASE.exists():
        return None
        
    latest_workspace = None
    latest_time = 0
    
    for item in WORKSPACE_BASE.iterdir():
        if item.is_dir() and item.name.startswith("ckad_run_"):
            # Prüft, ob task_map.json existiert, um sicherzustellen, dass es ein gültiger Workspace ist
            if (item / "task_map.json").exists():
                try:
                    # Nutzt den Änderungszeitpunkt
                    mod_time = item.stat().st_mtime
                    if mod_time > latest_time:
                        latest_time = mod_time
                        latest_workspace = item
                except OSError:
                    continue
                    
    return latest_workspace


def run_evaluation_mode():
    """Findet den letzten Workspace-Ordner und startet die Bewertung von dort (aus dem Projekt-Root)."""
    
    workspace_root = find_latest_workspace_root()

    if not workspace_root:
        CONSOLE.print("[bold red]❌ ERROR:[/bold red] Konnte keinen aktiven Workspace-Ordner ('ckad_run_...') finden unter: [cyan]{}[/cyan].".format(WORKSPACE_BASE))
        CONSOLE.print("Bitte starten Sie zuerst den Simulator mit [bold cyan]python3 simulator.py start[/bold cyan].")
        return

    # Bestätigung einholen
    CONSOLE.print(Panel(
        f"Du versuchst, den letzten erstellten Workspace: [bold cyan]{workspace_root.name}[/bold cyan] zu bewerten.\n"
        f"Der Test wird auf Basis der Dateien in [cyan]{workspace_root}[/cyan] ausgeführt.",
        title="[bold yellow]BESTÄTIGUNG DER BEWERTUNG[/bold yellow]",
        border_style="yellow"
    ))
    
    confirmation = questionary.confirm(
        f"Möchtest du '{workspace_root.name}' jetzt bewerten?",
        default=False
    ).ask()

    if confirmation:
        # Bewertung wird mit dem gefundenen Pfad gestartet
        evaluate_tasks(workspace_root)
    else:
        CONSOLE.print("[bold yellow]Bewertung abgebrochen.[/bold yellow]")


# --- HAUPT-EINSTIEGSPUNKT ---

if __name__ == "__main__":
    
    # Das Skript benötigt jetzt immer ein Argument
    if len(os.sys.argv) < 2:
        CONSOLE.print("[bold red]❌ ERROR:[/bold red] Bitte gib einen Modus an.")
        CONSOLE.print("Nutzung: [bold cyan]python3 simulator.py start[/bold cyan] (oder menu) oder [bold cyan]python3 simulator.py evaluate[/bold cyan]")
    
    elif os.sys.argv[1].lower() in ['start', 'menu']:
        main_menu()
        
    elif os.sys.argv[1].lower() == 'evaluate':
        run_evaluation_mode()
        
    else:
        CONSOLE.print("[bold red]❌ ERROR:[/bold red] Ungültiger Modus angegeben.")