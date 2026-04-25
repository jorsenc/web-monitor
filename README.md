# 🔍 web-monitor

Monitor de páginas web impulsado por IA que se ejecuta automáticamente con **GitHub Actions**. Comprueba si tus sitios están operativos, analiza el contenido con Claude (Anthropic) y te avisa por email si detecta problemas.

---

## ¿Cómo funciona?

1. GitHub Actions lanza el script según el horario configurado (por defecto, cada hora).
2. El script accede a cada URL de tu configuración y captura el HTML.
3. Claude analiza el contenido: comprueba el código HTTP, las palabras clave esperadas y posibles indicadores de error.
4. Si alguna página falla, se envía un email de alerta automáticamente.
5. El workflow de GitHub Actions marca el job como fallido si hay errores, lo que también genera una notificación desde GitHub.

> **Sin clave de Anthropic:** el script incluye un modo de análisis básico (sin IA) que funciona perfectamente para casos de uso sencillos.

---

## Estructura del repositorio

```
web-monitor/
├── .github/
│   └── workflows/
│       └── monitor.yml          # Workflow de GitHub Actions
├── github_actions_monitor.py    # Script principal
└── monitor_config.json          # Configuración de páginas y alertas
```

---

## Configuración rápida

### 1. Haz fork del repositorio

```bash
git clone https://github.com/jorsenc/web-monitor.git
cd web-monitor
```

### 2. Edita `monitor_config.json`

```json
{
  "pages": [
    {
      "name": "Mi Sitio Principal",
      "url": "https://ejemplo.com",
      "timeout": 30,
      "expected_keywords": ["Inicio", "Contacto"],
      "check_status_codes": [200]
    },
    {
      "name": "Mi Tienda",
      "url": "https://tienda.ejemplo.com",
      "timeout": 30,
      "expected_keywords": ["Añadir al carrito"],
      "check_status_codes": [200, 201]
    }
  ],
  "alerts": {
    "enabled": true,
    "type": "email"
  }
}
```

| Campo | Descripción |
|---|---|
| `name` | Nombre descriptivo de la página |
| `url` | URL completa a monitorizar |
| `timeout` | Segundos antes de considerar la petición fallida |
| `expected_keywords` | Palabras que deben aparecer en el HTML |
| `check_status_codes` | Códigos HTTP válidos (normalmente `[200]`) |

### 3. Configura los secrets en GitHub

Ve a **Settings → Secrets and variables → Actions** y añade:

| Secret | Obligatorio | Descripción |
|---|---|---|
| `ANTHROPIC_API_KEY` | No | Clave de la API de Anthropic (si no se añade, usa análisis básico) |
| `FROM_EMAIL` | Sí* | Email remitente |
| `EMAIL_PASSWORD` | Sí* | Contraseña o [App Password de Gmail](https://support.google.com/accounts/answer/185833) |
| `TO_EMAILS` | Sí* | Destinatarios separados por coma: `a@mail.com,b@mail.com` |
| `SMTP_SERVER` | No | Por defecto: `smtp.gmail.com` |
| `SMTP_PORT` | No | Por defecto: `587` |

*Obligatorios solo si tienes las alertas habilitadas (`"enabled": true`).

### 4. Ajusta la frecuencia (opcional)

Edita `.github/workflows/monitor.yml` y modifica el cron:

```yaml
schedule:
  - cron: '0 * * * *'      # Cada hora (por defecto)
  - cron: '*/30 * * * *'   # Cada 30 minutos
  - cron: '0 9 * * *'      # Cada día a las 9:00 UTC
```

---

## Ejecución manual

Desde la pestaña **Actions** de tu repositorio, selecciona el workflow *Web Monitor* y pulsa **Run workflow**.

---

## Ejecución local

```bash
pip install requests anthropic

export ANTHROPIC_API_KEY="tu-clave"        # opcional
export FROM_EMAIL="tu@gmail.com"
export EMAIL_PASSWORD="tu-contraseña"
export TO_EMAILS="destino@gmail.com"

python github_actions_monitor.py
```

---

## Coste estimado

| Escenario | Coste mensual aproximado |
|---|---|
| Sin `ANTHROPIC_API_KEY` (análisis básico) | **0 €** |
| 5 páginas · cada hora · con Claude Haiku | < 0,10 € |
| 5 páginas · cada hora · con Claude Sonnet | < 0,50 € |

Los nuevos usuarios de la API de Anthropic reciben créditos gratuitos de prueba (~5 $).

---

## Requisitos

- Python 3.10+
- Paquetes: `requests`, `anthropic`
- Cuenta en [Anthropic Console](https://console.anthropic.com) (opcional)
- Cuenta de Gmail con [App Passwords](https://support.google.com/accounts/answer/185833) activadas (para alertas)

---

## Licencia

MIT
