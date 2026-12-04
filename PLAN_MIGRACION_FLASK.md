# Plan de Migración: Interfaz CLINC → histclinic 1.3 (Flask)

## Resumen Ejecutivo

Este documento detalla el plan para migrar la interfaz gráfica del prototipo CLINC al sistema histclinic 1.3 basado en Flask. La migración se enfoca en transformar el frontend estático (HTML/CSS/JS vanilla) en una aplicación Flask con templates Jinja2, manteniendo el diseño y la experiencia de usuario.

**Tiempo estimado**: 150-250 horas (2-3 meses con 1 desarrollador full-time)

---

## 1. Análisis de Arquitectura

### 1.1 Estructura Actual de CLINC

```
clinc/
├── app/
│   ├── index.html          # Shell de la aplicación (login + layout)
│   ├── styles.css          # Sistema de diseño completo (1,200+ líneas)
│   ├── core.js             # Utilidades, iconos, router, componentes (350+ líneas)
│   ├── data.js             # Datos ficticios en memoria
│   ├── api.js              # Cliente API (mock)
│   ├── views-clinica.js    # Panel, admisiones, HCE
│   ├── views-diagnostico.js # Laboratorio, imagenología
│   ├── views-hospital.js   # Hospitalización, farmacia
│   ├── views-facturacion.js # Facturación, caja
│   ├── views-gestion.js    # Aseguradoras, contabilidad, nómina, auditoría
│   └── app.js              # Arranque y acciones globales
├── db/migrations/          # Esquema PostgreSQL (V001-V019)
└── server/                 # Backend Node.js (incompleto)
```

**Características técnicas:**
- Router basado en hash (`#/dashboard`, `#/hce`, etc.)
- Estado global en `window.CLINC`
- Componentes renderizados como strings HTML
- Sin framework frontend (vanilla JS)
- Modales y toasts dinámicos
- Gráficos SVG generados dinámicamente

### 1.2 Arquitectura Objetivo con Flask

```
histclinic/
├── app/
│   ├── __init__.py          # Inicialización Flask
│   ├── config.py            # Configuración
│   ├── models/              # SQLAlchemy models
│   ├── routes/              # Blueprints por módulo
│   │   ├── __init__.py
│   │   ├── auth.py          # Login, logout, RBAC
│   │   ├── dashboard.py     # Panel general
│   │   ├── admissions.py    # Admisiones y triaje
│   │   ├── hce.py           # Historia clínica
│   │   ├── hospitalization.py # Hospitalización
│   │   ├── laboratory.py    # Laboratorio
│   │   ├── imaging.py       # Imagenología
│   │   ├── pharmacy.py      # Farmacia
│   │   ├── billing.py       # Facturación
│   │   ├── insurance.py     # Aseguradoras
│   │   ├── accounting.py    # Contabilidad
│   │   ├── hr.py            # Nómina
│   │   └── audit.py         # Auditoría
│   ├── templates/           # Templates Jinja2
│   │   ├── base.html        # Layout principal
│   │   ├── login.html       # Página de login
│   │   ├── dashboard/
│   │   ├── admissions/
│   │   ├── hce/
│   │   ├── hospitalization/
│   │   ├── laboratory/
│   │   ├── imaging/
│   │   ├── pharmacy/
│   │   ├── billing/
│   │   ├── insurance/
│   │   ├── accounting/
│   │   ├── hr/
│   │   └── audit/
│   ├── static/
│   │   ├── css/
│   │   │   └── styles.css   # CSS de CLINC (migrado)
│   │   ├── js/
│   │   │   ├── core.js      # Core migrado a ES6 modules
│   │   │   ├── api.js       # Cliente API real
│   │   │   └── modules/     # Módulos por vista
│   │   └── img/
│   └── utils/               # Helpers, formatters
├── migrations/              # Alembic migrations
├── requirements.txt
└── run.py                   # Entry point
```

---

## 2. Estrategia de Migración

### 2.1 Enfoque: Incremental por Módulos

**Ventajas:**
- Permite testing progresivo
- Mantiene el sistema funcional durante la migración
- Facilita rollback si hay problemas
- Prioriza módulos críticos primero

**Orden de migración recomendado:**
1. **Fase 1**: Login + Layout base (Shell)
2. **Fase 2**: Dashboard (Panel general)
3. **Fase 3**: Admisiones y triaje
4. **Fase 4**: Historia clínica (HCE)
5. **Fase 5**: Laboratorio
6. **Fase 6**: Hospitalización
7. **Fase 7**: Facturación y caja
8. **Fase 8**: Farmacia
9. **Fase 9**: Imagenología
10. **Fase 10**: Aseguradoras
11. **Fase 11**: Contabilidad
12. **Fase 12**: Nómina
13. **Fase 13**: Auditoría

### 2.2 Técnicas de Migración

**JavaScript → Python:**
- `core.js` → `app/utils/helpers.py` (formatters, utils)
- `views-*.js` → Templates Jinja2 + JavaScript de cliente
- `data.js` → SQLAlchemy models + database seed
- `api.js` → `fetch` en JS + endpoints Flask

**Router hash → Flask routes:**
- `#/dashboard` → `/dashboard`
- `#/hce` → `/hce/<patient_id>`
- `#/laboratorio` → `/laboratorio`

**Estado global → Flask session + JavaScript:**
- `window.CLINC.state` → `session` Flask para datos persistentes
- Estado transitorio → JavaScript en cliente

---

## 3. Fase 1: Preparación del Entorno (20-30 horas)

### 3.1 Configuración del Proyecto Flask

**Archivo: `app/__init__.py`**
```python
from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager
from flask_migrate import Migrate
from config import Config

db = SQLAlchemy()
login_manager = LoginManager()
migrate = Migrate()

def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)

    db.init_app(app)
    login_manager.init_app(app)
    migrate.init_app(app, db)

    # Blueprints
    from app.routes import auth, dashboard, admissions, hce
    app.register_blueprint(auth.bp)
    app.register_blueprint(dashboard.bp)
    app.register_blueprint(admissions.bp)
    app.register_blueprint(hce.bp)

    # Configuración de login
    login_manager.login_view = 'auth.login'
    login_manager.login_message = 'Por favor inicia sesión para acceder.'

    return app
```

**Archivo: `app/config.py`**
```python
import os
from datetime import timedelta

class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'dev-secret-key-change-in-prod'
    SQLALCHEMY_DATABASE_URI = os.environ.get('DATABASE_URL') or \
        'postgresql://user:password@localhost/histclinic'
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    PERMANENT_SESSION_LIFETIME = timedelta(hours=8)
    BCV_RATE_URL = 'https://pydolarve.org/api/v1/dollar?page=bcv'
    IGTF_RATE = 0.03
```

**Archivo: `requirements.txt`**
```
Flask==3.0.0
Flask-SQLAlchemy==3.1.1
Flask-Login==0.6.3
Flask-Migrate==4.0.5
psycopg2-binary==2.9.9
python-dotenv==1.0.0
requests==2.31.0
Werkzeug==3.0.1
```

### 3.2 Migración de CSS

**Copiar y adaptar:**
```bash
# Copiar CSS de CLINC
cp clinc/app/styles.css histclinic/app/static/css/styles.css

# Modificar rutas relativas de imágenes si es necesario
```

**Adaptaciones necesarias:**
- Reemplazar variables CSS estáticas por variables dinámicas si se requiere theming
- Asegurar compatibilidad con todos los navegadores target
- Optimizar tamaño (minificar en producción)

### 3.3 Migración de Iconos SVG

**Crear archivo: `app/static/js/icons.js`**
```javascript
// Migrar PATHS de core.js
export const ICONS = {
  grid: '<rect x="3" y="3" width="7" height="7" rx="1.8"/>...',
  users: '<path d="M16 20v-1.5a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4V20"/>...',
  // ... todos los iconos de core.js
};

export function icon(name, cls = "") {
  const path = ICONS[name] || ICONS.grid;
  return `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"${cls ? ` class="${cls}"` : ""} aria-hidden="true">${path}</svg>`;
}
```

---

## 4. Fase 2: Login y Layout Base (30-40 horas)

### 4.1 Template Base

**Archivo: `app/templates/base.html`**
```html
<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <meta name="theme-color" content="#0b2f3a" />
  <title>{% block title %}CLINC · HIS-ERP Clínico{% endblock %}</title>
  <link rel="stylesheet" href="{{ url_for('static', filename='css/styles.css') }}" />
  {% block extra_css %}{% endblock %}
</head>
<body class="{% block body_class %}{% endblock %}">
  {% block content %}{% endblock %}

  <div id="modal-root"></div>
  <div id="toast-root" class="toast-root" aria-live="polite"></div>

  <script type="module" src="{{ url_for('static', filename='js/core.js') }}"></script>
  {% block extra_js %}{% endblock %}
</body>
</html>
```

### 4.2 Template de Login

**Archivo: `app/templates/login.html`**
```html
{% extends "base.html" %}

{% block title %}CLINC · Acceso{% endblock %}
{% block body_class %}login-page{% endblock %}

{% block content %}
<div class="login">
  <div class="login__visual">
    <div class="login__brand">
      <span class="brand-mark brand-mark--light">
        <svg viewBox="0 0 40 40" aria-hidden="true">
          <path d="M20 4c3.4 0 5.4 2.6 6.1 5.8.3 1.4 1.3 2.2 2.8 2.4C32 12.8 35 15 35 18.4c0 1.2-.5 2.3-1.4 3.1 1 .8 1.6 2 1.6 3.3 0 3.6-3.3 6-6.6 6.4-1.6.2-2.6 1-3 2.5-.7 2.9-2.6 5.3-5.6 5.3s-4.9-2.4-5.6-5.3c-.4-1.5-1.4-2.3-3-2.5C8.1 30.8 4.8 28.4 4.8 24.8c0-1.3.6-2.5 1.6-3.3-.9-.8-1.4-1.9-1.4-3.1 0-3.4 3-5.6 6.1-6.2 1.5-.2 2.5-1 2.8-2.4C14.6 6.6 16.6 4 20 4Z" fill="currentColor" opacity=".16"/>
          <path d="M20 13v14M13 20h14" stroke="currentColor" stroke-width="3.2" stroke-linecap="round"/>
        </svg>
      </span>
      <div>
        <strong>CLINC</strong>
        <span>HIS · ERP clínico</span>
      </div>
    </div>

    <div class="login__pitch">
      <span class="eyebrow eyebrow--light">Plataforma de salud integral</span>
      <h1>La historia clínica,<br />la operación y las finanzas<br /><em>en un solo lugar.</em></h1>
      <p>Historia clínica electrónica inmutable, laboratorio, imagenología, farmacia y facturación multimoneda diseñados para Venezuela.</p>
      <div class="login__chips">
        <span>HCE firmada</span><span>HL7 / DICOM</span><span>IGTF</span><span>BCV</span><span>VEN-NIF</span>
      </div>
    </div>

    <div class="login__stats">
      <div><strong>{{ stats.active_patients }}</strong><span>Pacientes activos</span></div>
      <div><strong>{{ stats.uptime }}%</strong><span>Disponibilidad</span></div>
      <div><strong>{{ stats.centers }}</strong><span>Centros conectados</span></div>
    </div>
    <div class="login__orbs" aria-hidden="true"></div>
  </div>

  <div class="login__panel">
    <form class="login__form" action="{{ url_for('auth.login') }}" method="post" autocomplete="off">
      <input type="hidden" name="csrf_token" value="{{ csrf_token() }}"/>

      <div class="login__form-head">
        <span class="eyebrow">Acceso institucional</span>
        <h2>Bienvenido de nuevo</h2>
        <p>Ingresa con tus credenciales corporativas.</p>
      </div>

      {% with messages = get_flashed_messages(with_categories=true) %}
        {% if messages %}
          {% for category, message in messages %}
            <div class="alert alert-{{ category }}">{{ message }}</div>
          {% endfor %}
        {% endif %}
      {% endwith %}

      <label class="field">
        <span>Correo o usuario</span>
        <div class="field__control">
          <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 6h16v12H4zM4 7l8 6 8-6" fill="none" stroke="currentColor" stroke-width="1.6"/></svg>
          <input type="text" name="username" value="{{ form.username.data or '' }}" placeholder="usuario@clinica.com" required />
        </div>
      </label>

      <label class="field">
        <span>Contraseña</span>
        <div class="field__control">
          <svg viewBox="0 0 24 24" aria-hidden="true"><rect x="5" y="10" width="14" height="10" rx="2" fill="none" stroke="currentColor" stroke-width="1.6"/><path d="M8 10V7a4 4 0 0 1 8 0v3" fill="none" stroke="currentColor" stroke-width="1.6"/></svg>
          <input type="password" name="password" id="login-pass" placeholder="••••••••" required />
          <button type="button" class="icon-button" id="toggle-pass" aria-label="Mostrar contraseña">
            <svg viewBox="0 0 24 24"><path d="M2 12s3.5-6 10-6 10 6 10 6-3.5 6-10 6S2 12 2 12Z" fill="none" stroke="currentColor" stroke-width="1.6"/><circle cx="12" cy="12" r="2.6" fill="none" stroke="currentColor" stroke-width="1.6"/></svg>
          </button>
        </div>
      </label>

      <div class="login__row">
        <label class="check"><input type="checkbox" name="remember" {% if form.remember.data %}checked{% endif %} /> <span>Recordarme</span></label>
        <a href="{{ url_for('auth.forgot_password') }}">¿Olvidaste tu contraseña?</a>
      </div>

      <button class="button button--primary button--full" type="submit">
        Ingresar al sistema
        <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M5 12h14m-5-5 5 5-5 5" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/></svg>
      </button>

      <div class="login__demo">
        <span class="dot"></span>
        Ambiente de producción · Sistema histclinic 1.3
      </div>
    </form>
    <p class="login__legal">© {{ current_year }} histclinic. Cumplimiento SENIAT, MPPS/SACS y SUSCERTE.</p>
  </div>
</div>
{% endblock %}

{% block extra_js %}
<script type="module">
  import { icon } from "{{ url_for('static', filename='js/icons.js') }}";

  document.getElementById('toggle-pass').addEventListener('click', function() {
    const input = document.getElementById('login-pass');
    input.type = input.type === 'password' ? 'text' : 'password';
  });
</script>
{% endblock %}
```

### 4.3 Route de Login

**Archivo: `app/routes/auth.py`**
```python
from flask import Blueprint, render_template, request, redirect, url_for, flash, session
from flask_login import login_user, logout_user, login_required, current_user
from werkzeug.security import check_password_hash
from app.models import User
from app.utils.helpers import get_system_stats
from datetime import datetime

bp = Blueprint('auth', __name__, url_prefix='/auth')

@bp.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard.index'))

    form = LoginForm()

    if request.method == 'POST' and form.validate_on_submit():
        user = User.query.filter_by(username=form.username.data).first()

        if user and check_password_hash(user.password_hash, form.password.data):
            login_user(user, remember=form.remember.data)
            user.last_login = datetime.utcnow()
            db.session.commit()

            next_page = request.args.get('next')
            return redirect(next_page) if next_page else redirect(url_for('dashboard.index'))
        else:
            flash('Usuario o contraseña incorrectos', 'danger')

    stats = get_system_stats()
    return render_template('login.html', form=form, stats=stats, current_year=datetime.now().year)

@bp.route('/logout')
@login_required
def logout():
    logout_user()
    flash('Has cerrado sesión correctamente', 'success')
    return redirect(url_for('auth.login'))

@bp.route('/forgot-password')
def forgot_password():
    return render_template('auth/forgot_password.html')
```

### 4.4 Template de Layout (App Shell)

**Archivo: `app/templates/app_layout.html`**
```html
{% extends "base.html" %}

{% block body_class %}app-page{% endblock %}

{% block content %}
<div id="app" class="app">
  <aside class="sidebar" id="sidebar">
    <div class="sidebar__head">
      <span class="brand-mark">
        <svg viewBox="0 0 40 40" aria-hidden="true">
          <path d="M20 4c3.4 0 5.4 2.6 6.1 5.8.3 1.4 1.3 2.2 2.8 2.4C32 12.8 35 15 35 18.4c0 1.2-.5 2.3-1.4 3.1 1 .8 1.6 2 1.6 3.3 0 3.6-3.3 6-6.6 6.4-1.6.2-2.6 1-3 2.5-.7 2.9-2.6 5.3-5.6 5.3s-4.9-2.4-5.6-5.3c-.4-1.5-1.4-2.3-3-2.5C8.1 30.8 4.8 28.4 4.8 24.8c0-1.3.6-2.5 1.6-3.3-.9-.8-1.4-1.9-1.4-3.1 0-3.4 3-5.6 6.1-6.2 1.5-.2 2.5-1 2.8-2.4C14.6 6.6 16.6 4 20 4Z" fill="currentColor" opacity=".2"/>
          <path d="M20 13v14M13 20h14" stroke="currentColor" stroke-width="3.2" stroke-linecap="round"/>
        </svg>
      </span>
      <div class="sidebar__brand">
        <strong>CLINC</strong>
        <span>HIS · ERP clínico</span>
      </div>
      <button class="sidebar__collapse" id="sidebar-toggle" aria-label="Contraer menú">
        <svg viewBox="0 0 24 24"><path d="M15 6l-6 6 6 6" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/></svg>
      </button>
    </div>

    <div class="sidebar__org">
      <span class="org-avatar">{{ current_user.center_initials }}</span>
      <div>
        <strong>{{ current_user.center_name }}</strong>
        <span>{{ current_user.center_location }}</span>
      </div>
      <svg class="org-chevron" viewBox="0 0 24 24"><path d="M8 10l4 4 4-4" fill="none" stroke="currentColor" stroke-width="1.8"/></svg>
    </div>

    <nav class="nav" id="nav">
      {% block nav_items %}
        {% include 'partials/nav_items.html' %}
      {% endblock %}
    </nav>

    <div class="sidebar__foot">
      <div class="sync-card">
        <span class="sync-card__icon">
          <svg viewBox="0 0 24 24"><path d="M12 3v3m0 12v3M3 12h3m12 0h3M5.6 5.6l2.1 2.1m8.6 8.6 2.1 2.1m0-12.8-2.1 2.1m-8.6 8.6-2.1 2.1" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"/></svg>
        </span>
        <div>
          <strong>BCV sincronizado</strong>
          <span>1 USD = Bs. {{ bcv_rate|number_format(2) }} · hace {{ bcv_updated }}</span>
        </div>
      </div>
      <div class="sidebar__user">
        <span class="avatar">{{ current_user.initials }}</span>
        <div>
          <strong>{{ current_user.full_name }}</strong>
          <span>{{ current_user.role }}</span>
        </div>
        <button class="icon-button" aria-label="Cerrar sesión" onclick="window.location.href='{{ url_for('auth.logout') }}'">
          <svg viewBox="0 0 24 24"><path d="M15 5h3a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2h-3M10 12h9m-4-4 4 4-4 4" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/></svg>
        </button>
      </div>
    </div>
  </aside>

  <div class="main">
    <header class="topbar">
      <button class="icon-button topbar__menu" id="mobile-menu" aria-label="Abrir menú">
        <svg viewBox="0 0 24 24"><path d="M4 7h16M4 12h16M4 17h16" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/></svg>
      </button>
      <div class="topbar__crumb">
        <span>{{ current_user.center_name }}</span>
        <svg viewBox="0 0 24 24"><path d="M9 6l6 6-6 6" fill="none" stroke="currentColor" stroke-width="1.6"/></svg>
        <strong id="crumb">{{ page_title }}</strong>
      </div>

      <div class="topbar__search">
        <svg viewBox="0 0 24 24"><circle cx="11" cy="11" r="6.5" fill="none" stroke="currentColor" stroke-width="1.6"/><path d="m16 16 4 4" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"/></svg>
        <input type="search" id="global-search" placeholder="Buscar paciente, HC, factura…" />
        <kbd>⌘ K</kbd>
      </div>

      <div class="topbar__actions">
        <div class="status-pill"><span class="dot"></span> Sistemas operativos</div>
        <button class="icon-button notification" aria-label="Notificaciones" data-action="notifications">
          <svg viewBox="0 0 24 24"><path d="M6 9a6 6 0 0 1 12 0c0 5 2 6 2 6H4s2-1 2-6Z" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linejoin="round"/><path d="M10 19a2 2 0 0 0 4 0" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"/></svg>
          {% if notification_count > 0 %}
            <span class="notification__badge">{{ notification_count }}</span>
          {% endif %}
        </button>
        <button class="topbar__user" data-action="profile">
          <span class="avatar avatar--sm">{{ current_user.initials }}</span>
          <span class="topbar__user-name">{{ current_user.full_name }}</span>
          <svg viewBox="0 0 24 24"><path d="M8 10l4 4 4-4" fill="none" stroke="currentColor" stroke-width="1.7"/></svg>
        </button>
      </div>
    </header>

    <main class="view" id="view" tabindex="-1">
      {% block page_content %}{% endblock %}
    </main>
  </div>
</div>
{% endblock %}

{% block extra_js %}
<script type="module">
  import { icon } from "{{ url_for('static', filename='js/icons.js') }}";
  import { initSidebar, initSearch } from "{{ url_for('static', filename='js/core.js') }}";

  document.addEventListener('DOMContentLoaded', () => {
    initSidebar();
    initSearch();
  });
</script>
{% endblock %}
```

---

## 5. Fase 3: Dashboard (Panel General) (20-30 horas)

### 5.1 Template de Dashboard

**Archivo: `app/templates/dashboard/index.html`**
```html
{% extends "app_layout.html" %}

{% block title %}Panel General{% endblock %}
{% block page_title %}Panel general{% endblock %}

{% block page_content %}
{{ page_head(
  eyebrow="hoy · " + today|date("d MMM YYYY") + " · turno mañana",
  title="Buenos días, " + current_user.first_name,
  subtitle=current_user.center_name + " · " + current_user.center_location + ". Resumen de la operación asistencial y financiera de hoy.",
  meta=[
    '<span class="badge badge--green">BCV 1 USD = Bs. ' + bcv_rate|number_format(2) + '</span>',
    '<span class="badge badge--gray">Actualizado hace ' + bcv_updated + '</span>',
    '<span class="badge badge--violet">' + centers_count|string + ' centros conectados</span>'
  ],
  actions=[
    '<button class="button button--ghost" data-action="view-shift">' + icon('calendar') + ' Cambiar turno</button>',
    '<button class="button button--primary" data-action="new-admission">' + icon('plus') + ' Nueva admisión</button>'
  ]
) }}

<div class="grid grid--4">
  {% for kpi in kpis %}
    {{ kpi_card(kpi) }}
  {% endfor %}
</div>

<div class="grid grid--sidebar mt-16">
  <div class="grid">
    <section class="card">
      <div class="card__head">
        <div>
          <h2>Flujo de pacientes</h2>
          <p>Atenciones registradas por día · todas las sedes</p>
        </div>
        <div class="segmented" style="margin-left:auto">
          <button class="active">7 días</button><button>30 días</button><button>Trimestre</button>
        </div>
      </div>
      <div class="chart-legend">
        <span><i style="background:#0e7c72"></i>Atendidos</span>
        <span><i style="background:#8ba6ad"></i>Promedio móvil</span>
        <span style="margin-left:auto;color:var(--green);font-weight:700">{{ icon('arrow-up') }} 12,4 % vs. periodo anterior</span>
      </div>
      <div class="chart-wrap">
        {{ sparkline(patient_flow_chart) }}
      </div>
    </section>

    <div class="grid grid--2">
      <section class="card">
        <div class="card__head">
          <div><h2>Ocupación de camas</h2><p>{{ bed_occupied }} de {{ bed_total }} camas habilitadas</p></div>
          <button class="icon-button" aria-label="Ver hospitalización" onclick="window.location.href='{{ url_for('hospitalization.index') }}'">
            {{ icon('arrow-right') }}
          </button>
        </div>
        <div class="card__body">
          {{ donut_chart(bed_occupancy_data, occupancy_percent|string + '%', 'ocupación') }}
        </div>
      </section>

      <section class="card">
        <div class="card__head">
          <div><h2>Alertas clínicas</h2><p>Requieren revisión del equipo</p></div>
          {{ badge(critical_alerts|length|string + ' activas', 'red') }}
        </div>
        <div class="card__body" style="padding-top:6px">
          {{ alert_list(critical_alerts) }}
        </div>
        <div class="card__foot">
          <button class="button button--soft button--sm" data-action="critical-list">{{ icon('alert-triangle') }} Ver bandeja de alertas</button>
          <span class="small muted" style="margin-left:auto">{{ unacknowledged_alerts }} sin acuse</span>
        </div>
      </section>
    </div>
  </div>

  <div class="grid">
    <section class="card">
      <div class="card__head">
        <div><h2>Cierre de caja</h2><p>Resumen de ingresos del día</p></div>
        <button class="icon-button" aria-label="Ver facturación" onclick="window.location.href='{{ url_for('billing.index') }}'">
          {{ icon('arrow-right') }}
        </button>
      </div>
      <div class="card__body">
        {{ cash_summary(cash_data) }}
      </div>
      <div class="card__foot">
        <button class="button button--primary button--full" data-action="close-shift">{{ icon('lock') }} Cerrar turno</button>
      </div>
    </section>

    <section class="card">
      <div class="card__head">
        <div><h2>Cola de admisiones</h2><p>{{ waiting_count }} pacientes en espera</p></div>
        <button class="icon-button" aria-label="Ver admisiones" onclick="window.location.href='{{ url_for('admissions.index') }}'">
          {{ icon('arrow-right') }}
        </button>
      </div>
      <div class="card__body">
        {{ admission_queue(admissions) }}
      </div>
      <div class="card__foot">
        <button class="button button--ghost button--sm" data-action="refresh-queue">{{ icon('refresh') }} Actualizar</button>
      </div>
    </section>
  </div>
</div>
{% endblock %}
```

### 5.2 Route de Dashboard

**Archivo: `app/routes/dashboard.py`**
```python
from flask import Blueprint, render_template
from flask_login import login_required, current_user
from app.models import Admission, Bed, Patient, Invoice
from app.utils.helpers import get_bcv_rate, format_money
from datetime import datetime, timedelta
from sqlalchemy import func

bp = Blueprint('dashboard', __name__, url_prefix='/dashboard')

@bp.route('/')
@login_required
def index():
    today = datetime.utcnow().date()
    yesterday = today - timedelta(days=1)

    # KPIs
    admissions_today = Admission.query.filter(
        func.date(Admission.created_at) == today
    ).count()

    patients_active = Patient.query.filter_by(status='active').count()

    revenue_today = db.session.query(func.sum(Invoice.total)).filter(
        func.date(Invoice.created_at) == today,
        Invoice.status == 'paid'
    ).scalar() or 0

    waiting_patients = Admission.query.filter_by(status='waiting').count()

    # Ocupación de camas
    bed_total = Bed.query.filter_by(active=True).count()
    bed_occupied = Bed.query.filter_by(active=True, occupied=True).count()
    occupancy_percent = int((bed_occupied / bed_total * 100)) if bed_total > 0 else 0

    # Datos de gráficos
    patient_flow_chart = get_patient_flow_chart(7)  # Últimos 7 días

    # Alertas críticas
    critical_alerts = get_critical_alerts()

    # Resumen de caja
    cash_data = get_cash_summary(today)

    # Cola de admisiones
    admissions = Admission.query.filter_by(status='waiting').order_by(
        Admission.triage_level.asc(), Admission.created_at.asc()
    ).limit(10).all()

    kpis = [
        {
            'label': 'Admisiones hoy',
            'value': str(admissions_today),
            'unit': 'pacientes',
            'trend': '+12% vs ayer',
            'trend_kind': 'up',
            'color': 'teal',
            'tint': 'teal',
            'icon': 'user-plus'
        },
        {
            'label': 'Pacientes activos',
            'value': str(patients_active),
            'unit': 'total',
            'trend': '+3% vs mes',
            'trend_kind': 'up',
            'color': 'blue',
            'tint': 'blue',
            'icon': 'users'
        },
        {
            'label': 'Ingresos del día',
            'value': format_money(revenue_today, 'USD'),
            'unit': '',
            'trend': '+8% vs ayer',
            'trend_kind': 'up',
            'color': 'green',
            'tint': 'green',
            'icon': 'cash'
        },
        {
            'label': 'En espera',
            'value': str(waiting_patients),
            'unit': 'triaje',
            'trend': '-2 vs hace 1h',
            'trend_kind': 'down',
            'color': 'amber',
            'tint': 'amber',
            'icon': 'clock'
        }
    ]

    return render_template(
        'dashboard/index.html',
        page_title='Panel general',
        today=today,
        bcv_rate=get_bcv_rate(),
        bcv_updated='4 min',
        centers_count=current_user.organization.centers.count(),
        kpis=kpis,
        patient_flow_chart=patient_flow_chart,
        bed_occupied=bed_occupied,
        bed_total=bed_total,
        occupancy_percent=occupancy_percent,
        critical_alerts=critical_alerts,
        unacknowledged_alerts=len([a for a in critical_alerts if not a.acknowledged]),
        cash_data=cash_data,
        waiting_count=waiting_patients,
        admissions=admissions
    )
```

### 5.3 Helpers Python

**Archivo: `app/utils/helpers.py`**
```python
from flask import session
from datetime import datetime
import requests

def get_bcv_rate():
    """Obtiene la tasa de cambio del BCV"""
    try:
        response = requests.get('https://pydolarve.org/api/v1/dollar?page=bcv', timeout=5)
        if response.status_code == 200:
            data = response.json()
            return float(data[0]['price'])
    except:
        pass
    return session.get('bcv_rate', 36.50)

def format_money(amount, currency='USD'):
    """Formatea montos de dinero"""
    if currency == 'VES':
        return f"Bs. {amount:,.2f}"
    elif currency == 'EUR':
        return f"€ {amount:,.2f}"
    return f"$ {amount:,.2f}"

def calculate_igtf(amount_usd, method):
    """Calcula el IGTF (3% sobre pagos en divisas)"""
    rate = 0.03
    applies_to = ['credit_card_foreign', 'debit_card_foreign', 'cash_foreign']

    if method in applies_to:
        igtf_usd = amount_usd * rate
        return {
            'igtf_usd': igtf_usd,
            'igtf_ves': igtf_usd * get_bcv_rate(),
            'applies': True,
            'rate': rate
        }
    return {'igtf_usd': 0, 'igtf_ves': 0, 'applies': False, 'rate': rate}

def get_system_stats():
    """Estadísticas del sistema para la página de login"""
    from app.models import Patient, Organization
    return {
        'active_patients': Patient.query.filter_by(status='active').count(),
        'uptime': 98.6,
        'centers': Organization.query.count()
    }

def get_patient_flow_chart(days=7):
    """Genera datos para el gráfico de flujo de pacientes"""
    from app.models import Admission
    from datetime import timedelta

    labels = []
    values = []
    for i in range(days):
        date = datetime.utcnow().date() - timedelta(days=days-1-i)
        labels.append(date.strftime('%d/%m'))
        count = Admission.query.filter(
            func.date(Admission.created_at) == date
        ).count()
        values.append(count)

    return {'labels': labels, 'values': values}

def get_critical_alerts():
    """Obtiene alertas clínicas críticas"""
    from app.models import LabResult, AllergyAlert
    alerts = []

    # Resultados de laboratorio críticos
    critical_labs = LabResult.query.filter(
        LabResult.is_critical == True,
        LabResult.acknowledged == False
    ).all()

    for lab in critical_labs:
        alerts.append({
            'type': 'danger',
            'icon': 'alert-triangle',
            'title': f"{lab.test_name}: {lab.value} {lab.unit}",
            'detail': f"{lab.patient.name} · {lab.order_id}",
            'side': 'Crítico',
            'time': format_time_ago(lab.created_at)
        })

    return alerts

def format_time_ago(dt):
    """Formatea tiempo relativo"""
    from datetime import datetime
    now = datetime.utcnow()
    diff = now - dt

    if diff.days > 0:
        return f"hace {diff.days}d"
    hours = diff.seconds // 3600
    if hours > 0:
        return f"hace {hours}h"
    minutes = (diff.seconds % 3600) // 60
    return f"hace {minutes}min"
```

### 5.4 Custom Jinja2 Filters

**Archivo: `app/utils/filters.py`**
```python
from flask import Blueprint
from jinja2 import Environment

def register_filters(app):
    @app.template_filter('number_format')
    def number_format(value, decimals=2):
        return f"{value:,.{decimals}f}"

    @app.template_filter('date')
    def date_filter(value, format='%d/%m/%Y'):
        if value:
            return value.strftime(format)
        return ''

    @app.template_filter('money')
    def money_filter(value, currency='USD'):
        return format_money(value, currency)

    @app.template_filter('time_ago')
    def time_ago_filter(value):
        return format_time_ago(value)
```

---

## 6. Fase 4: Admisiones y Triaje (25-35 horas)

### 6.1 Template de Admisiones

**Archivo: `app/templates/admissions/index.html`**
```html
{% extends "app_layout.html" %}

{% block title %}Admisiones y Triaje{% endblock %}
{% block page_title %}Admisiones y triaje{% endblock %}

{% block page_content %}
{{ page_head(
  eyebrow="Admisiones",
  title="Admisiones y triaje",
  subtitle="Recepción, clasificación y asignación de pacientes.",
  meta=[
    '<span class="badge badge--red">' + waiting_count|string + ' en espera</span>',
    '<span class="badge badge--amber">' + triage_2|string + ' emergencias</span>'
  ],
  actions=[
    '<button class="button button--ghost" data-action="triage-guide">' + icon('clipboard') + ' Protocolo de triaje</button>',
    '<button class="button button--primary" data-action="new-admission">' + icon('plus') + ' Nueva admisión</button>'
  ]
) }}

{{ tabs([
  {'id': 'todos', 'label': 'Todos', 'count': total_count},
  {'id': 'espera', 'label': 'En espera', 'count': waiting_count},
  {'id': 'triage1', 'label': 'Rojo', 'count': triage_1},
  {'id': 'triage2', 'label': 'Naranja', 'count': triage_2},
  {'id': 'triage3', 'label': 'Amarillo', 'count': triage_3},
  {'id': 'triage4', 'label': 'Verde', 'count': triage_4},
  {'id': 'triage5', 'label': 'Azul', 'count': triage_5}
], active_tab, 'admissions-tab') }}

<div class="card mt-16">
  <div class="card__head">
    <div>
      <h2>Cola de atención</h2>
      <p>Pacientes en sala de espera · {{ waiting_count }} en triaje activo</p>
    </div>
    <div class="flex" style="margin-left:auto;gap:8px">
      <input type="search" class="input" placeholder="Buscar por nombre, HC o cédula..." style="width:280px;height:36px" />
      <button class="button button--ghost button--sm" data-action="refresh-queue">{{ icon('refresh') }}</button>
    </div>
  </div>
  <div class="card__body" style="padding:0">
    <div class="table-wrap">
      <table class="table">
        <thead>
          <tr>
            <th>Paciente</th>
            <th>HC</th>
            <th>Triaje</th>
            <th>Motivo</th>
            <th>Llegada</th>
            <th>Tiempo espera</th>
            <th>Médico</th>
            <th>Acciones</th>
          </tr>
        </thead>
        <tbody>
          {% for admission in admissions %}
          <tr data-action="view-admission" data-id="{{ admission.id }}">
            <td>
              <div class="table__patient">
                {{ avatar(admission.patient.initials) }}
                <div>
                  <strong>{{ admission.patient.name }}</strong>
                  <span>{{ admission.patient.age }} años · {{ admission.patient.sex }}</span>
                </div>
              </div>
            </td>
            <td class="mono">{{ admission.patient.hc }}</td>
            <td>{{ triage_badge(admission.triage_level) }}</td>
            <td>{{ admission.reason|truncate(40) }}</td>
            <td>{{ admission.created_at|date('%H:%M') }}</td>
            <td>
              <span class="badge badge--{{ admission.wait_time_kind }}">{{ admission.wait_time }}</span>
            </td>
            <td>{{ admission.doctor.name }}</td>
            <td>
              <div class="flex" style="gap:6px">
                <button class="button button--ghost button--sm" data-action="assign-doctor" data-id="{{ admission.id }}">{{ icon('stethoscope') }}</button>
                <button class="button button--primary button--sm" data-action="start-consultation" data-id="{{ admission.id }}">{{ icon('arrow-right') }}</button>
              </div>
            </td>
          </tr>
          {% else %}
          <tr>
            <td colspan="8" style="text-align:center;padding:40px">
              {{ empty_state('Sin pacientes en espera', 'No hay admisiones pendientes en este momento.') }}
            </td>
          </tr>
          {% endfor %}
        </tbody>
      </table>
    </div>
  </div>
</div>
{% endblock %}

{% block extra_js %}
<script type="module">
  import { initAdmissions } from "{{ url_for('static', filename='js/modules/admissions.js') }}";

  document.addEventListener('DOMContentLoaded', () => {
    initAdmissions();
  });
</script>
{% endblock %}
```

### 6.2 Route de Admisiones

**Archivo: `app/routes/admissions.py`**
```python
from flask import Blueprint, render_template, request, jsonify, flash, redirect, url_for
from flask_login import login_required, current_user
from app.models import Admission, Patient, User
from app.utils.helpers import format_time_ago
from datetime import datetime, timedelta

bp = Blueprint('admissions', __name__, url_prefix='/admissions')

@bp.route('/')
@login_required
def index():
    tab = request.args.get('tab', 'todos')

    # Query base
    query = Admission.query.filter_by(status='waiting')

    # Filtros por tab
    if tab == 'espera':
        query = query.filter_by(status='waiting')
    elif tab == 'triage1':
        query = query.filter_by(triage_level=1)
    elif tab == 'triage2':
        query = query.filter_by(triage_level=2)
    elif tab == 'triage3':
        query = query.filter_by(triage_level=3)
    elif tab == 'triage4':
        query = query.filter_by(triage_level=4)
    elif tab == 'triage5':
        query = query.filter_by(triage_level=5)

    admissions = query.order_by(
        Admission.triage_level.asc(),
        Admission.created_at.asc()
    ).all()

    # Calcular tiempos de espera
    for admission in admissions:
        wait_minutes = int((datetime.utcnow() - admission.created_at).total_seconds() / 60)
        admission.wait_time = f"{wait_minutes} min"
        admission.wait_time_kind = 'red' if wait_minutes > 60 else 'amber' if wait_minutes > 30 else 'green'

    # Contadores
    waiting_count = Admission.query.filter_by(status='waiting').count()
    triage_counts = {
        1: Admission.query.filter_by(triage_level=1, status='waiting').count(),
        2: Admission.query.filter_by(triage_level=2, status='waiting').count(),
        3: Admission.query.filter_by(triage_level=3, status='waiting').count(),
        4: Admission.query.filter_by(triage_level=4, status='waiting').count(),
        5: Admission.query.filter_by(triage_level=5, status='waiting').count(),
    }

    return render_template(
        'admissions/index.html',
        page_title='Admisiones y triaje',
        active_tab=tab,
        admissions=admissions,
        waiting_count=waiting_count,
        total_count=Admission.query.count(),
        triage_1=triage_counts[1],
        triage_2=triage_counts[2],
        triage_3=triage_counts[3],
        triage_4=triage_counts[4],
        triage_5=triage_counts[5]
    )

@bp.route('/new', methods=['GET', 'POST'])
@login_required
def new():
    if request.method == 'POST':
        # Procesar formulario de nueva admisión
        patient_id = request.form.get('patient_id')
        admission_type = request.form.get('type')
        triage_level = int(request.form.get('triage_level', 3))
        reason = request.form.get('reason')
        doctor_id = request.form.get('doctor_id')
        insurer_id = request.form.get('insurer_id')
        area = request.form.get('area')
        phone = request.form.get('phone')
        notes = request.form.get('notes')

        admission = Admission(
            patient_id=patient_id,
            type=admission_type,
            triage_level=triage_level,
            reason=reason,
            doctor_id=doctor_id,
            insurer_id=insurer_id,
            area=area,
            phone=phone,
            notes=notes,
            created_by=current_user.id
        )

        db.session.add(admission)
        db.session.commit()

        flash(f'Admisión registrada con éxito. Triaje nivel {triage_level}', 'success')
        return redirect(url_for('admissions.index'))

    # GET: mostrar formulario
    patients = Patient.query.filter_by(status='active').all()
    doctors = User.query.filter(User.role.in_(['doctor', 'specialist'])).all()

    return render_template(
        'admissions/new.html',
        patients=patients,
        doctors=doctors
    )

@bp.route('/<int:id>/assign', methods=['POST'])
@login_required
def assign_doctor(id):
    admission = Admission.query.get_or_404(id)
    doctor_id = request.form.get('doctor_id')

    admission.doctor_id = doctor_id
    admission.assigned_at = datetime.utcnow()
    admission.assigned_by = current_user.id

    db.session.commit()

    flash('Médico asignado correctamente', 'success')
    return redirect(url_for('admissions.index'))
```

---

## 7. Helpers Jinja2 (componentes UI)

**Archivo: `app/templates/helpers.py` (o crear funciones en `app/utils/jinja_helpers.py`)**

```python
from markupsafe import Markup

def page_head(eyebrow='', title='', subtitle='', meta='', actions=''):
    """Genera el encabezado de página"""
    meta_html = ''
    if meta:
        if isinstance(meta, list):
            meta_html = '<div class="page-head__meta">' + ' '.join(meta) + '</div>'
        else:
            meta_html = '<div class="page-head__meta">' + meta + '</div>'

    actions_html = ''
    if actions:
        if isinstance(actions, list):
            actions_html = '<div class="page-head__actions">' + ' '.join(actions) + '</div>'
        else:
            actions_html = '<div class="page-head__actions">' + actions + '</div>'

    return Markup(f'''
    <div class="page-head">
      <div>
        <span class="eyebrow">{eyebrow}</span>
        <h1>{title}</h1>
        <p>{subtitle}</p>
        {meta_html}
      </div>
      {actions_html}
    </div>
    ''')

def kpi_card(kpi):
    """Genera una tarjeta KPI"""
    trend_class = f"trend--{kpi.get('trend_kind', 'muted')}"
    trend_icon = ''
    if kpi.get('trend_kind') == 'up':
        trend_icon = '<svg viewBox="0 0 24 24"><path d="M12 20V5m-6 6 6-6 6 6" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"/></svg>'
    elif kpi.get('trend_kind') == 'down':
        trend_icon = '<svg viewBox="0 0 24 24"><path d="M12 4v15m6-6-6 6-6-6" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"/></svg>'

    return Markup(f'''
    <article class="card kpi" style="--kpi-color:var(--{kpi.get('color', 'teal')});--kpi-tint:var(--{kpi.get('tint', 'teal')}-soft)">
      <div class="kpi__top">
        <span class="kpi__icon">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">{kpi.get('icon_path', '')}</svg>
        </span>
        <span class="kpi__label">{kpi.get('label')}</span>
      </div>
      <div class="kpi__value">{kpi.get('value')}{kpi.get('unit', f'<small>{kpi.get("unit")}</small>') if kpi.get('unit') else ''}</div>
      <div class="kpi__bottom">
        <span class="trend {trend_class}">{trend_icon}{kpi.get('trend')}</span>
        <span>{kpi.get('note')}</span>
      </div>
    </article>
    ''')

def badge(text, kind='gray'):
    """Genera un badge"""
    return Markup(f'<span class="badge badge--{kind}">{text}</span>')

def triage_badge(level):
    """Genera badge de triaje"""
    labels = {
        1: ('Rojo', 'red'),
        2: ('Naranja', 'amber'),
        3: ('Amarillo', 'amber'),
        4: ('Verde', 'green'),
        5: ('Azul', 'blue')
    }
    label, kind = labels.get(level, ('Azul', 'blue'))
    return Markup(f'<span class="triage triage--{level}"><b>{level}</b>{label}</span>')

def avatar(initials, cls=''):
    """Genera avatar con iniciales"""
    return Markup(f'<span class="avatar {cls}">{initials}</span>')

def tabs(items, active, action):
    """Genera tabs"""
    tabs_html = []
    for item in items:
        active_class = 'active' if item['id'] == active else ''
        count_html = f' <span class="tab__count">{item["count"]}</span>' if item.get('count') is not None else ''
        tabs_html.append(f'''
        <button class="tab {active_class}" data-action="{action}" data-value="{item['id']}">
          {item['label']}{count_html}
        </button>
        ''')
    return Markup(f'<div class="tabs">{"".join(tabs_html)}</div>')

def empty_state(title, detail):
    """Genera estado vacío"""
    return Markup(f'''
    <div class="empty">
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6"><path d="M3 20v-1a6 6 0 0 1 6-6h4a6 6 0 0 1 6 6v1M12 2a5 5 0 0 1 5 5v5a5 5 0 0 1-10 0V7a5 5 0 0 1 5-5Z"/></svg>
      <strong>{title}</strong>
      <p>{detail}</p>
    </div>
    ''')

def icon(name):
    """Genera icono SVG (simplificado)"""
    # En producción, esto cargaría desde un diccionario de iconos
    return Markup(f'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"></svg>')
```

---

## 8. JavaScript del Cliente (migración)

### 8.1 Core.js migrado

**Archivo: `app/static/js/core.js`**
```javascript
// Migración de core.js de CLINC a ES6 modules

export function esc(s) {
  return String(s ?? "").replace(/[&<>"']/g, (c) =>
    ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c])
  );
}

export function initSidebar() {
  const toggle = document.getElementById('sidebar-toggle');
  const sidebar = document.getElementById('sidebar');

  if (toggle && sidebar) {
    toggle.addEventListener('click', () => {
      sidebar.classList.toggle('is-collapsed');
    });
  }
}

export function initSearch() {
  const searchInput = document.getElementById('global-search');

  if (searchInput) {
    searchInput.addEventListener('keydown', (e) => {
      if ((e.metaKey || e.ctrlKey) && e.key === 'k') {
        e.preventDefault();
        searchInput.focus();
      }
      if (e.key === 'Enter') {
        performSearch(searchInput.value);
      }
    });
  }
}

async function performSearch(query) {
  if (!query.trim()) return;

  try {
    const response = await fetch(`/api/search?q=${encodeURIComponent(query)}`);
    const results = await response.json();
    showSearchResults(results, query);
  } catch (error) {
    console.error('Search error:', error);
  }
}

function showSearchResults(results, query) {
  // Implementar modal de resultados de búsqueda
  // Similar a C.actions["global-search"] en CLINC
}

export function showToast({ title, detail, kind = 'info' }) {
  const root = document.getElementById('toast-root');
  const toast = document.createElement('div');
  toast.className = `toast toast--${kind}`;
  toast.innerHTML = `
    <strong>${esc(title)}</strong>
    <span>${esc(detail)}</span>
  `;
  root.appendChild(toast);

  setTimeout(() => {
    toast.classList.add('is-hidden');
    setTimeout(() => toast.remove(), 300);
  }, 4000);
}

export function showModal({ eyebrow, title, subtitle, body, footer, wide = false }) {
  const root = document.getElementById('modal-root');
  const modal = document.createElement('div');
  modal.className = `modal-backdrop ${wide ? 'modal--wide' : ''}`;
  modal.innerHTML = `
    <div class="modal">
      <div class="modal__head">
        <span class="eyebrow">${esc(eyebrow)}</span>
        <h2>${esc(title)}</h2>
        <p>${esc(subtitle)}</p>
        <button class="icon-button modal__close" aria-label="Cerrar">
          <svg viewBox="0 0 24 24"><path d="M6 6l12 12M18 6L6 18" fill="none" stroke="currentColor" stroke-width="1.6"/></svg>
        </button>
      </div>
      <div class="modal__body">${body}</div>
      <div class="modal__foot">${footer}</div>
    </div>
  `;

  root.appendChild(modal);

  modal.querySelector('.modal__close').addEventListener('click', () => {
    modal.remove();
  });

  modal.addEventListener('click', (e) => {
    if (e.target === modal) modal.remove();
  });

  return modal;
}
```

### 8.2 Módulo de Admisiones

**Archivo: `app/static/js/modules/admissions.js`**
```javascript
import { showModal, showToast } from '../core.js';

export function initAdmissions() {
  // Botón nueva admisión
  document.querySelectorAll('[data-action="new-admission"]').forEach(btn => {
    btn.addEventListener('click', showNewAdmissionModal);
  });

  // Botón protocolo de triaje
  document.querySelectorAll('[data-action="triage-guide"]').forEach(btn => {
    btn.addEventListener('click', showTriageGuide);
  });

  // Botón actualizar cola
  document.querySelectorAll('[data-action="refresh-queue"]').forEach(btn => {
    btn.addEventListener('click', refreshQueue);
  });

  // Filas de tabla
  document.querySelectorAll('tr[data-action="view-admission"]').forEach(row => {
    row.addEventListener('click', () => {
      const id = row.dataset.id;
      window.location.href = `/admissions/${id}`;
    });
  });
}

function showNewAdmissionModal() {
  showModal({
    eyebrow: 'Admisiones · nuevo ingreso',
    title: 'Registrar admisión',
    subtitle: 'Alta de paciente en urgencias, consulta externa u hospitalización.',
    wide: true,
    body: `
      <form id="admission-form" action="/admissions/new" method="post" class="form-grid">
        <!-- Campos del formulario -->
      </form>
    `,
    footer: `
      <button class="button button--ghost" data-close>Cancelar</button>
      <button class="button button--primary" type="submit" form="admission-form">Registrar admisión</button>
    `
  });
}

function showTriageGuide() {
  showModal({
    eyebrow: 'Protocolo clínico',
    title: 'Clasificación de triaje',
    subtitle: 'Escala de 5 niveles adoptada por el centro.',
    wide: true,
    body: `
      <!-- Tabla de protocolo de triaje -->
    `,
    footer: `
      <button class="button button--ghost" data-close>Cerrar</button>
    `
  });
}

async function refreshQueue() {
  try {
    const response = await fetch('/admissions?tab=espera');
    const html = await response.text();
    // Actualizar tabla sin recargar página completa
    document.querySelector('.table-wrap').innerHTML =
      new DOMParser().parseFromString(html, 'text/html').querySelector('.table-wrap').innerHTML;
    showToast({ title: 'Cola actualizada', detail: 'Sincronizada con recepción' });
  } catch (error) {
    showToast({ title: 'Error', detail: 'No se pudo actualizar la cola', kind: 'error' });
  }
}
```

---

## 9. API Endpoints

### 9.1 Búsqueda Global

**Archivo: `app/routes/api.py`**
```python
from flask import Blueprint, jsonify, request
from flask_login import login_required
from app.models import Patient, Invoice, LabOrder, ImagingStudy

bp = Blueprint('api', __name__, url_prefix='/api')

@bp.route('/search')
@login_required
def search():
    query = request.args.get('q', '').lower().strip()

    if not query:
        return jsonify({'total': 0, 'results': []})

    # Buscar pacientes
    patients = Patient.query.filter(
        db.or_(
            Patient.name.ilike(f'%{query}%'),
            Patient.hc.ilike(f'%{query}%'),
            Patient.id_number.ilike(f'%{query}%')
        )
    ).limit(10).all()

    # Buscar facturas
    invoices = Invoice.query.filter(
        db.or_(
            Invoice.number.ilike(f'%{query}%'),
            Invoice.client_name.ilike(f'%{query}%')
        )
    ).limit(10).all()

    # Buscar órdenes de laboratorio
    lab_orders = LabOrder.query.filter(
        db.or_(
            LabOrder.order_id.ilike(f'%{query}%'),
            LabOrder.test_name.ilike(f'%{query}%')
        )
    ).limit(10).all()

    results = {
        'patients': [{'id': p.id, 'name': p.name, 'hc': p.hc} for p in patients],
        'invoices': [{'id': i.id, 'number': i.number, 'client': i.client_name} for i in invoices],
        'lab_orders': [{'id': o.id, 'order_id': o.order_id, 'test': o.test_name} for o in lab_orders]
    }

    return jsonify({
        'total': len(results['patients']) + len(results['invoices']) + len(results['lab_orders']),
        'results': results
    })
```

---

## 10. Timeline Detallado

| Fase | Módulo | Horas | Hitos |
|------|--------|-------|-------|
| 1 | Preparación entorno | 20-30 | ✓ Flask configurado<br>✓ CSS migrado<br>✓ Iconos migrados |
| 2 | Login + Layout | 30-40 | ✓ Login funcional<br>✓ Layout base<br>✓ Autenticación Flask-Login |
| 3 | Dashboard | 20-30 | ✓ KPIs funcionales<br>✓ Gráficos<br>✓ Alertas |
| 4 | Admisiones | 25-35 | ✓ Lista de admisiones<br>✓ Nueva admisión<br>✓ Triaje |
| 5 | HCE | 30-40 | ✓ Banner paciente<br>✓ Signos vitales<br>✓ Notas SOAP |
| 6 | Laboratorio | 25-35 | ✓ Worklist<br>✓ Resultados<br>✓ Validación |
| 7 | Hospitalización | 20-30 | ✓ Mapa de camas<br>✓ Kardex<br>✓ Plan de cuidados |
| 8 | Facturación | 30-40 | ✓ Lista de facturas<br>✓ Pagos<br>✓ IGTF |
| 9 | Farmacia | 20-30 | ✓ Inventario<br>✓ Despachos<br>✓ Lotes |
| 10 | Imagenología | 20-30 | ✓ Worklist RIS<br>✓ Visor DICOM<br>✓ Informes |
| 11 | Aseguradoras | 15-25 | ✓ Convenios<br>✓ Autorizaciones |
| 12 | Contabilidad | 20-30 | ✓ Libro diario<br>✓ Impuestos |
| 13 | Nómina | 15-25 | ✓ Empleados<br>✓ Nómina |
| 14 | Auditoría | 15-25 | ✓ Logs<br>✓ Reportes |
| 15 | Testing + Bugfix | 30-50 | ✓ Tests E2E<br>✓ Correcciones |
| **Total** | | **315-515** | |

---

## 11. Riesgos y Mitigaciones

### 11.1 Riesgos Técnicos

| Riesgo | Impacto | Probabilidad | Mitigación |
|--------|---------|--------------|------------|
| Diferencias en modelos de datos existentes | Alto | Media | Realizar análisis de gaps antes de iniciar; crear script de migración de datos |
| Compatibilidad de CSS con browsers antiguos | Medio | Baja | Usar Autoprefixer; testing cross-browser |
| Performance con muchas transacciones JS | Medio | Media | Implementar debounce/throttle; considerar virtual scrolling |
| Complejidad de sincronización estado JS ↔ Python | Alto | Alta | Mantener estado mínimo en JS; usar session Flask para persistencia |

### 11.2 Riesgos de Proyecto

| Riesgo | Impacto | Probabilidad | Mitigación |
|--------|---------|--------------|------------|
| Scope creep (agregar funcionalidades no planificadas) | Alto | Alta | Definir MVP claramente; usar backlog priorizado |
| Falta de recursos del equipo | Alto | Media | Planificar buffer de tiempo; priorizar módulos críticos |
| Cambios en diseño durante migración | Medio | Media | Congelar diseño antes de iniciar; aprobar cambios formalmente |

---

## 12. Recomendaciones

### 12.1 Desarrollo

1. **Usar entorno virtual**: `python -m venv venv`
2. **Version control**: Git con branches por feature
3. **Code review**: Revisión de código antes de merge
4. **Testing continuo**: pytest + coverage
5. **Documentación**: Docstrings en Python, comentarios en código complejo

### 12.2 Despliegue

1. **Docker**: Contenerizar aplicación
2. **CI/CD**: GitHub Actions o GitLab CI
3. **Monitoreo**: Sentry para errores, logs estructurados
4. **Backups**: Backups diarios de PostgreSQL
5. **SSL**: Certificado Let's Encrypt en producción

### 12.3 Optimización

1. **Minificar CSS/JS en producción**
2. **CDN para assets estáticos**
3. **Caching de templates Jinja2**
4. **Database indexing** en queries frecuentes
5. **Lazy loading** de módulos no críticos

---

## 13. Próximos Pasos Inmediatos

1. **Setup inicial** (8 horas):
   ```bash
   cd histclinic
   python -m venv venv
   source venv/bin/activate  # o venv\Scripts\activate en Windows
   pip install -r requirements.txt
   flask db init
   flask db migrate -m "Initial migration"
   flask db upgrade
   ```

2. **Copiar assets** (2 horas):
   ```bash
   cp clinc/app/styles.css histclinic/app/static/css/
   # Migrar iconos SVG a js/icons.js
   ```

3. **Implementar Fase 2** (Login + Layout):
   - Crear `app/templates/base.html`
   - Crear `app/templates/login.html`
   - Crear `app/routes/auth.py`
   - Probar login/logout

4. **Validar con stakeholder**:
   - Demo de login funcional
   - Aprobación de diseño visual
   - Feedback de UX

---

## 14. Recursos de Referencia

- **Flask Documentation**: https://flask.palletsprojects.com/
- **Jinja2 Docs**: https://jinja.palletsprojects.com/
- **Flask-Login**: https://flask-login.readthedocs.io/
- **SQLAlchemy**: https://docs.sqlalchemy.org/
- **CSS de CLINC**: `clinc/app/styles.css`
- **JavaScript de CLINC**: `clinc/app/core.js`, `clinc/app/views-*.js`

---

**Documento versión**: 1.0
**Fecha**: 2026-11-03
**Autor**: Migración CLINC → histclinic 1.3
