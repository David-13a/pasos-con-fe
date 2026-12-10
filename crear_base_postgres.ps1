# Crea la base de datos PostgreSQL de la tienda (se ejecuta UNA sola vez).
#
#   cd c:\proyectos\tienda_zapatos
#   powershell -ExecutionPolicy Bypass -File .\crear_base_postgres.ps1
#
# Te pedirá UNA vez la contraseña del usuario "postgres" (la que pusiste al instalar PostgreSQL).
# La tienda usa su propio usuario "pasosconfe", con una contraseña larga que este script inventa
# y guarda en el archivo .env (no lo compartas).

$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

$psql = Get-ChildItem "C:\Program Files\PostgreSQL\*\bin\psql.exe" -ErrorAction SilentlyContinue |
    Sort-Object FullName -Descending | Select-Object -First 1 -ExpandProperty FullName
if (-not $psql) { throw "No encontré PostgreSQL en C:\Program Files\PostgreSQL." }

$base = "pasosconfe"
$usuario = "pasosconfe"

function New-Clave([int]$largo) {
    $letras = [char[]]"abcdefghijkmnopqrstuvwxyzABCDEFGHJKLMNPQRSTUVWXYZ23456789"
    $bytes = New-Object byte[] $largo
    [Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($bytes)
    -join ($bytes | ForEach-Object { $letras[$_ % $letras.Length] })
}

# Si ya existe .env, se reutiliza la misma contraseña (se puede volver a ejecutar sin problema).
$envArchivo = Join-Path $PSScriptRoot ".env"
$clave = $null; $secreto = $null
if (Test-Path $envArchivo) {
    foreach ($l in Get-Content $envArchivo) {
        if ($l -match '^POSTGRES_PASSWORD=(.+)$') { $clave = $Matches[1] }
        if ($l -match '^SECRET_KEY=(.+)$') { $secreto = $Matches[1] }
    }
}
if (-not $clave) { $clave = New-Clave 32 }
if (-not $secreto) { $secreto = New-Clave 50 }

$sql = @"
SELECT 'CREATE ROLE $usuario LOGIN'
WHERE NOT EXISTS (SELECT FROM pg_roles WHERE rolname = '$usuario')\gexec
ALTER ROLE $usuario WITH LOGIN CREATEDB PASSWORD '$clave';
SELECT 'CREATE DATABASE $base OWNER $usuario'
WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = '$base')\gexec
SELECT 'Base lista: ' || datname || ' (' || pg_encoding_to_char(encoding) || ')' FROM pg_database WHERE datname = '$base';
"@
$tmp = Join-Path $env:TEMP ("pf-" + [guid]::NewGuid() + ".sql")
[IO.File]::WriteAllText($tmp, $sql)
try {
    Write-Host "`n1/4  Creando la base '$base' en PostgreSQL..." -ForegroundColor Cyan
    Write-Host "     Escribe la contraseña del usuario postgres (no se ve mientras escribes):"
    & $psql -h localhost -U postgres -d postgres -v ON_ERROR_STOP=1 -q -t -f $tmp
    if ($LASTEXITCODE -ne 0) { throw "PostgreSQL no aceptó la conexión. Revisa la contraseña de postgres y vuelve a intentar." }
} finally {
    Remove-Item $tmp -Force -ErrorAction SilentlyContinue
}

$contenido = @"
# Conexión de la tienda a PostgreSQL. PRIVADO: no lo compartas ni lo subas a internet.
POSTGRES_DB=$base
POSTGRES_USER=$usuario
POSTGRES_PASSWORD=$clave
POSTGRES_HOST=localhost
POSTGRES_PORT=5432
SECRET_KEY=$secreto
"@
[IO.File]::WriteAllText($envArchivo, $contenido)

$py = Join-Path $PSScriptRoot "venv\Scripts\python.exe"

Write-Host "`n2/4  Creando las tablas..." -ForegroundColor Cyan
& $py manage.py migrate --noinput
if ($LASTEXITCODE -ne 0) { throw "Falló la creación de las tablas." }

Write-Host "`n3/4  Pasando tus productos, marcas y stock desde SQLite..." -ForegroundColor Cyan
$datos = Join-Path $PSScriptRoot "datos_desde_sqlite.json"
$hayProductos = & $py manage.py shell -c "from tienda.models import Producto; print(Producto.objects.exists())"
if ((Test-Path $datos) -and ($hayProductos -notmatch "True")) {
    & $py manage.py loaddata $datos
    if ($LASTEXITCODE -ne 0) { throw "Falló el paso de datos." }
} else {
    Write-Host "     (ya había productos en PostgreSQL, o no hay datos que pasar: no se toca nada)"
}

Write-Host "`n4/4  Comprobando que todo funciona..." -ForegroundColor Cyan
& $py manage.py test tienda
if ($LASTEXITCODE -ne 0) { throw "Alguna prueba falló." }

Write-Host "`nListo. La tienda ya usa PostgreSQL." -ForegroundColor Green
Write-Host "Ahora crea tu usuario del panel:  .\venv\Scripts\python manage.py createsuperuser"
