"""Execute the notebook from its directory and preserve outputs even on failure."""
from pathlib import Path
import os
import tempfile
import nbformat
from nbclient import NotebookClient

root = Path(__file__).resolve().parent
os.environ.setdefault('MPLCONFIGDIR', str(Path(tempfile.gettempdir()) / 'module8-matplotlib'))
notebook_path = root / 'module_8.ipynb'
notebook = nbformat.read(notebook_path, as_version=4)
client = NotebookClient(notebook, timeout=300, kernel_name='python3',
                        resources={'metadata':{'path':str(root)}})
try:
    client.execute()
finally:
    nbformat.write(notebook,notebook_path)
print('Notebook executed successfully; outputs retained.')
