# Validador de versión de bytecode Java

`validate-java-version.py` valida que **cada archivo `.class`** de un WAR, JAR,
EAR o directorio (incluidos los JARs anidados a cualquier profundidad) esté
compilado en una versión de Java no superior a la indicada (default: **Java 8**).

## Dependencias

- **Python 3** en el `PATH`. No requiere nada más: no usa JDK, Maven, `unzip`
  ni librerías de terceros (solo módulos estándar: `zipfile`, `struct`).

## Uso

```bash
python3 validate-java-version.py <ruta-war|jar|dir> [versión-máxima]
```

| Argumento | Obligatorio | Descripción |
|---|---|---|
| `ruta` | Sí | Un archivo `.war`, `.jar` o `.ear`, o un directorio (se recursa por el sistema de archivos) |
| `versión-máxima` | No | Versión de Java objetivo. Default: `8` (también acepta `11`, `17`, ..., `27`) |

### Ejemplos

```bash
python3 validate-java-version.py miapp.war
python3 validate-java-version.py miapp.war 11
python3 validate-java-version.py target/classes
python3 validate-java-version.py miapp.war > reporte.txt
```

## Cómo leer la salida

Para cada `.class` que exceda la versión objetivo se imprime su etiqueta
(`<archivo>!<jar anidado>!<clase>`), su estado y la explicación:

```
[OK]      miapp.war!WEB-INF/lib/libX-1.0.jar!META-INF/versions/9/com/x/Foo.class
          -> requiere Java 9+ (major 53), pero existe su equivalente Java 8 (major 52) en 'com/x/Foo.class'
[OK]      miapp.war!WEB-INF/lib/libY-1.0.jar!module-info.class
          -> requiere Java 9+ (major 53), pero solo en module-path; classpath de Java 8 la ignora
[PELIGRO] miapp.war!WEB-INF/classes/com/miapp/Bar.class
          -> requiere Java 17+ (major 61); NO existe versión Java 8 de esta clase
```

| Estado | Significado |
|---|---|
| `[OK]` | La clase excede la versión objetivo **pero es inofensiva**: `module-info.class` (solo se usa en module-path), o está en `META-INF/versions/N/` (multi-release) y su equivalente base sí está compilado en la versión objetivo, o es una clase aditiva nueva que la VM antigua jamás carga |
| `[PELIGRO]` | La clase excede la versión objetivo y **no existe** versión compatible; el artefacto fallaría en esa JVM |

Al final se imprime el **Resumen** (archivo analizado, total de `.class`,
cantidad de peligrosas/inofensivas y, solo si hay `[PELIGRO]`, la versión
mínima de Java requerida).

## Códigos de salida

| Código | Significado |
|---|---|
| `0` | Compatible con la versión objetivo (0 `[PELIGRO]`) |
| `1` | Hay al menos una clase `[PELIGRO]` (o error de uso) |

Útil en CI: si la salida es distinta de `0`, el artefacto no debe desplegarse
en la JVM objetivo.

## Notas

- **Multi-release JARs** (`META-INF/versions/N/`): esas clases solo se cargan
  en JVMs ≥ N; el script verifica que la clase base (en la raíz del JAR) esté
  compilada en la versión objetivo.
- **`module-info.class`**: solo se procesa en *module-path* (Java 9+); en
  classpath (p. ej. un WAR en Tomcat) siempre se ignora.
- El script **no modifica** ningún archivo: solo lee.
