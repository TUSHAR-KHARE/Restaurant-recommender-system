"""Execute a copy of the accepted notebook with this analytical environment."""
import argparse
import hashlib
import json
import os
import sys
import time
from pathlib import Path

import nbformat
from nbclient import NotebookClient
from jupyter_client import KernelManager
from jupyter_client.kernelspec import KernelSpecManager

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'Restaurant-recommendation-system-indore.ipynb'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=Path('analysis-output/eda-executed.ipynb'))
    args = parser.parse_args()
    output = args.output.resolve()
    if not output.is_relative_to(ROOT / 'analysis-output') or output.suffix != '.ipynb':
        parser.error('Place the notebook copy under analysis-output/ with an .ipynb suffix.')
    reference_path = output.with_suffix('.reference.json')
    execution_path = output.with_suffix('.execution.json')
    if any(p.exists() for p in [output, reference_path, execution_path]):
        parser.error('Choose a new output filename; existing analytical results are never overwritten.')
    output.parent.mkdir(parents=True, exist_ok=True)
    original_hash = hashlib.sha256(SOURCE.read_bytes()).hexdigest()
    notebook = nbformat.read(SOURCE, as_version=4)
    nbformat.validate(notebook)
    original_count = len(notebook.cells)
    for cell in notebook.cells:
        if cell.cell_type == 'code':
            cell.outputs = []
            cell.execution_count = None
    # Only the temporary in-memory copy receives a result-export cell.
    export = (
        'import sys as _sys, importlib.metadata as _metadata\n'
        'from pathlib import Path as _Path\n'
        f'_Path({str(reference_path)!r}).write_text(json.dumps(reference, ensure_ascii=False, indent=2, allow_nan=False), encoding="utf8")\n'
        '_runtime = {"python": _sys.version, "prefix": _sys.prefix, "executable": _sys.executable, '
        '"versions": {n: _metadata.version(n) for n in ["numpy", "pandas", "scipy", "scikit-learn", "matplotlib", "seaborn", "nbclient", "nbformat", "ipykernel"]}, '
        '"module_paths": {"numpy": np.__file__, "pandas": pd.__file__, "matplotlib": matplotlib.__file__, "seaborn": sns.__file__}}\n'
        f'_Path({str(execution_path)!r}).write_text(json.dumps(_runtime, indent=2), encoding="utf8")\n'
    )
    notebook.cells.append(nbformat.v4.new_code_cell(export, metadata={'tags': ['qualification-export-only']}))
    specs = KernelSpecManager(kernel_dirs=[str(Path(sys.prefix) / 'share/jupyter/kernels')])
    manager = KernelManager(kernel_name='python3', kernel_spec_manager=specs)
    if Path(manager.format_kernel_cmd()[0]).resolve() != Path(sys.executable).resolve():
        raise RuntimeError('The kernel must use the analytical interpreter running this script.')
    environment = dict(os.environ, PYTHONPATH='', PYTHONNOUSERSITE='1', PYTHONDONTWRITEBYTECODE='1')
    for variable, folder in [('IPYTHONDIR', '.ipython'), ('MPLCONFIGDIR', '.matplotlib'), ('JUPYTER_RUNTIME_DIR', '.jupyter-runtime')]:
        directory = output.parent / folder
        directory.mkdir(exist_ok=True)
        environment[variable] = str(directory)
    started = time.perf_counter()
    print('Executing the accepted notebook in a fresh analytical kernel...', flush=True)
    try:
        client = NotebookClient(notebook, km=manager, timeout=180, allow_errors=False,
                                record_timing=False, resources={'metadata': {'path': str(ROOT)}})
        client.execute(env=environment)
    except Exception:
        nbformat.write(notebook, output.with_suffix('.failed.ipynb'))
        raise
    finally:
        if manager.has_kernel:
            manager.shutdown_kernel(now=True)
    notebook.cells = notebook.cells[:original_count]
    nbformat.validate(notebook)
    nbformat.write(notebook, output)
    runtime = json.loads(execution_path.read_text(encoding='utf8'))
    assert Path(runtime['prefix']).resolve() == Path(sys.prefix).resolve()
    assert all(Path(p).resolve().is_relative_to(Path(sys.prefix).resolve()) for p in runtime['module_paths'].values())
    assert hashlib.sha256(SOURCE.read_bytes()).hexdigest() == original_hash
    code = [c for c in notebook.cells if c.cell_type == 'code']
    errors = [o for c in code for o in c.outputs if o.output_type == 'error']
    assert not errors
    reference = json.loads(reference_path.read_text(encoding='utf8'))
    assert set(reference['questions']) == {f'Q{i}' for i in range(1, 11)}
    runtime.update(source_sha256=original_hash,original_notebook_unchanged=True,
                   executed_code_cells=len(code),execution_counts=[c.execution_count for c in code],
                   error_outputs=len(errors),png_outputs=sum('image/png' in o.get('data', {}) for c in code for o in c.outputs),
                   questions=sorted(reference['questions']),export_cell_removed=True,
                   seconds=time.perf_counter()-started)
    execution_path.write_text(json.dumps(runtime,indent=2),encoding='utf8')
    print(f'Completed {len(code)} code cells and all ten questions. Original notebook unchanged.')


if __name__ == '__main__':
    main()
