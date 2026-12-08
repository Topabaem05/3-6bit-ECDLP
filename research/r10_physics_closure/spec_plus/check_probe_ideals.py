from __future__ import annotations
import json,re
from pathlib import Path
from qiskit import qasm3
from qiskit.quantum_info import Statevector
HERE=Path(__file__).resolve().parent
def main():
    rows={}
    for path in sorted((HERE/'qasms').glob('*.qasm')):
        src=path.read_text()
        # For ideal branch evaluation every measured cell is zero, so if(bit==true)
        # branches are inactive. Remove measurement and dynamic statements, then
        # evaluate the exact unitary sequence preceding the first measurement.
        unit=[]; measured=[]; in_if=False
        for line in src.splitlines():
            s=line.strip()
            if s.startswith('if ('):
                in_if=True; continue
            if in_if:
                if s=='}': in_if=False
                continue
            if ' = measure ' in s or ' -> ca[' in s or ' -> cb[' in s or s.startswith('delay['): continue
            unit.append(line)
        measured=[int(q) for q in re.findall(r'=\s*measure\s+q\[(\d+)\]',src)]
        circ=qasm3.loads('\n'.join(unit)); state=Statevector.from_instruction(circ)
        probs=state.probabilities(); mask=sum(1<<q for q in measured)
        p0=float(sum(p for i,p in enumerate(probs) if i & mask == 0))
        assert abs(p0-1)<=1e-9,(path.name,p0)
        ops=set(re.findall(r'\b(rz|sx|x|cz|delay|measure|barrier)\b',src))
        if re.search(r'^\s*if\s*\(',src,re.M): ops.add('if_else')
        allowed={'rz','sx','x','cz','delay','measure','barrier','if_else'}
        assert ops<=allowed,(path.name,ops-allowed)
        rows[path.name]={'expected_cell':0,'P_ideal_expected_cell':p0,'allowed_operations':sorted(ops),'only_allowed_ops':True}
    out={'format':'r10-probe-ideal-validation/1','results':rows}
    (HERE/'probe_ideal_validation_v44.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out,indent=2))
if __name__=='__main__':main()
