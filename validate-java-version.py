#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
validate-java-version.py <ruta-war|jar|dir> [version-maxima (default: 8)]

Valida CADA .class (directo y dentro de JARs/WARs anidados a cualquier
profundidad). Para cada clase que exceda la version maxima indica si es
inofensiva y si existe su equivalente compilado en la version objetivo:
  - module-info.class      -> solo se usa en module-path, Java 8 lo ignora
  - META-INF/versions/N/.. -> multi-release: se verifica que exista la
                              clase base compilado en la version objetivo
                              (o que sea una clase aditiva que nunca se carga)

Salida: 0 si no hay clases [PELIGRO]; 1 si las hay.

Autor: Ortega Avila, Miguel Angel
"""
import zipfile, struct, sys, os, io

BANNER = """
██████╗  ███████╗ ██╗  ██╗
██╔══██╗ ╚══███╔╝ ╚██╗██╔╝
██████╔╝   ███╔╝   ╚███╔╝
██╔══██╗  ███╔╝    ██╔██╗
██████╔╝ ███████╗ ██╔╝ ██╗
╚═════╝  ╚══════╝ ╚═╝  ╚═╝
  ────────────────────────────────────────
   Validador de versión de bytecode Java
   Autor: Ortega Avila, Miguel Angel
  ────────────────────────────────────────
"""

def main():
    if len(sys.argv) < 2:
        sys.exit(f"Uso: {sys.argv[0]} <war|jar|directorio> [maxJava (8 por defecto)]")
    target = sys.argv[1]
    max_java = int(sys.argv[2]) if len(sys.argv) > 2 else 8
    MAX = 44 + max_java  # major = 44 + versión (Java 8 -> 52)

    NAMES = {45:'1.1',46:'1.2',47:'1.3',48:'1.4',49:'5',50:'6',51:'7',52:'8 (LTS)',
             53:'9',54:'10',55:'11 (LTS)',56:'12',57:'13',58:'14',59:'15',60:'16',
             61:'17 (LTS)',62:'18',63:'19',64:'20',65:'21 (LTS)',66:'22',67:'23',
             68:'24',69:'25 (LTS)',70:'26',71:'27'}

    total = 0
    findings = []   # (etiqueta, major, status)
    PELIGRO, OK = 'PELIGRO', 'OK'

    def major(data):
        if len(data) < 8 or data[:4] != b'\xca\xfe\xba\xbe':
            return None
        return struct.unpack('>H', data[6:8])[0]

    def evaluate(jar_label, classes):
        """classes: dict {entryName: major} de UN archivo (jar/war/dir de clases)."""
        nonlocal total
        for n, v in sorted(classes.items()):
            total += 1
            if v is None or v <= MAX:
                continue
            req = f"requiere Java {v-44}+ (major {v})"
            if n == 'module-info.class' or n.endswith('/module-info.class'):
                findings.append((f"{jar_label}!{n}", v,
                    f"{OK}: {req}, pero solo en module-path; classpath de Java {max_java} la ignora"))
            elif 'META-INF/versions/' in n:
                base = n.split('META-INF/versions/', 1)[1].split('/', 1)[1]
                if base in classes:
                    bv = classes[base]
                    if bv is not None and bv <= MAX:
                        findings.append((f"{jar_label}!{n}", v,
                            f"{OK}: {req}, pero existe su equivalente Java {bv-44} (major {bv}) en '{base}'"))
                    else:
                        findings.append((f"{jar_label}!{n}", v,
                            f"{PELIGRO}: {req}; el equivalente base NO está en Java {max_java} (major {bv})"))
                else:
                    findings.append((f"{jar_label}!{n}", v,
                        f"{OK}: {req}, pero es clase aditiva nueva; Java {max_java} nunca la carga"))
            else:
                findings.append((f"{jar_label}!{n}", v,
                    f"{PELIGRO}: {req}; NO existe versión Java {max_java} de esta clase"))

    def classes_of(zf_bytes):
        """Devuelve {entryName: major} y lista de sub-archives (jar/war/ear) de un zip."""
        classes, nested = {}, []
        zf = zipfile.ZipFile(io.BytesIO(zf_bytes))
        for info in zf.infolist():
            if info.is_dir():
                continue
            data = zf.read(info)
            if info.filename.endswith('.class'):
                classes[info.filename] = major(data)
            elif info.filename.endswith(('.jar', '.war', '.ear')):
                nested.append((info.filename, data))
        zf.close()
        return classes, nested

    def scan_zip(zf_bytes, label):
        classes, nested = classes_of(zf_bytes)
        evaluate(label, classes)
        for name, data in nested:
            scan_zip(data, f"{label}!{name}")

    def scan_file(path, label=None):
        nonlocal total
        label = label or path
        with open(path, 'rb') as f:
            data = f.read()
        if label.endswith(('.jar', '.war', '.ear')):
            scan_zip(data, label)
        else:  # .class suelto
            v = major(data)
            total += 1
            if v is not None and v > MAX:
                findings.append((path, v,
                    f"{PELIGRO}: requiere Java {v-44}+ (major {v}); NO existe versión Java {max_java}"))

    if os.path.isdir(target):
        for root, dirs, files in os.walk(target):
            for f in sorted(files):
                p = os.path.join(root, f)
                if f.endswith(('.class', '.jar', '.war', '.ear')):
                    scan_file(p)
    elif target.endswith(('.war', '.jar', '.ear')):
        scan_file(target)
    else:
        sys.exit(f"Error: no soportado: {target} (usa .war/.jar/.ear o un directorio)")

    n_peligro = sum(1 for x in findings if x[2].startswith(PELIGRO))
    n_ok = sum(1 for x in findings if x[2].startswith(OK))

    print(BANNER)
    if findings:
        for label, v, status in findings:
            print(f"[{status.split(':', 1)[0]}] {label}")
            print(f"        -> {status.split(':', 1)[1].strip()}")
    else:
        print("Ninguna clase supera la versión objetivo.")

    print()
    print("  ─────────────── Resumen ───────────────")
    print(f"Archivo analizado    : {target}")
    print(f"Total .class         : {total}")
    print(f"Clases > Java {max_java}: {len(findings)}  ({n_peligro} peligrosas, {n_ok} inofensivas)")
    if n_peligro:
        reqs = sorted({v for l, v, s in findings if s.startswith(PELIGRO)})
        print(f"!! Versión mínima de Java requerida: {max(reqs)-44}+")

    sys.exit(1 if n_peligro else 0)

if __name__ == '__main__':
    main()
