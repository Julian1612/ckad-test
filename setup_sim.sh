#!/bin/bash
# 
# CKAD Simulator Setup Skript
# Fügt die Funktion 'evaluate' zu deiner aktuellen Shell-Sitzung hinzu.
# ----------------------------------------------------------------------

# Definiert den absoluten Pfad des Simulator-Hauptordners
CKAD_SIM_PATH="/Users/julianschneider/coding/k8s/test"

# Definiert die 'evaluate' Shell-Funktion
evaluate() {
  echo -e "\n✨ Starting Evaluation..."
  # Führt das Python-Skript mit dem 'evaluate'-Argument aus
  python3 "$CKAD_SIM_PATH/simulator.py" evaluate "$@"
}

echo ""
echo "=========================================================="
echo "✅ CKAD Simulator Setup abgeschlossen! "
echo "Der Befehl 'evaluate' ist jetzt in DIESER Shell-Sitzung verfügbar."
echo "Führe dazu in neuen Terminals aus: [bold green]source setup_sim.sh[/bold green]"
echo "=========================================================="
echo ""
