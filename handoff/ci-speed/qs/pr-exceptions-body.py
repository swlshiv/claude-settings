import subprocess
rules = subprocess.run(['python3', 'lint/compliance_probes.py', 'lines', '.', '--base', 'origin/main'], capture_output=True, text=True).stdout
print(rules)
