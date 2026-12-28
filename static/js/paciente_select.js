/**
 * Buscador inteligente de pacientes.
 * Convierte cualquier <select name="paciente_id"> en un campo de texto
 * con autocompletado por nombre, apellido, cédula/RIF o teléfono.
 * El <select> original queda oculto pero conserva su name/value,
 * por lo que los formularios siguen enviando paciente_id igual que antes.
 */
(function () {
    'use strict';

    function norm(s) {
        return (s || '').toString().toLowerCase()
            .normalize('NFD').replace(/[\u0300-\u036f]/g, '');
    }

    function extraerDatos(opt) {
        // Intenta sacar cédula/teléfono del texto de la opción
        const text = opt.textContent.trim();
        const value = opt.value;
        const cedulaMatch = text.match(/(?:c[eé]dula|rif|ci)\s*[:\-]?\s*([VvEeJjGgPp]-?[\d\-]+)/i)
            || text.match(/\b([VvEeJjGgPp]-?\d[\d\-]{5,})\b/);
        const telMatch = text.match(/(\+?\d[\d\s\-()]{7,}\d)/);
        return {
            value: value,
            label: text,
            busqueda: norm(text + ' ' + (cedulaMatch ? cedulaMatch[1] : '') + ' ' + (telMatch ? telMatch[1] : ''))
        };
    }

    function mejorarSelect(select) {
        if (select.dataset.pacienteSearchInit) return;
        if (!select.name || select.name !== 'paciente_id') return;
        if (select.closest('.paciente-search-wrap')) return;
        // Solo selects con opciones de pacientes (value numérico)
        const opciones = [...select.options].filter(o => o.value);
        if (opciones.length < 2) return;

        select.dataset.pacienteSearchInit = '1';
        const eraRequerido = select.hasAttribute('required');

        const wrap = document.createElement('div');
        wrap.className = 'paciente-search-wrap position-relative';
        select.parentNode.insertBefore(wrap, select);
        wrap.appendChild(select);
        select.style.display = 'none';
        select.removeAttribute('required');
        select.classList.remove('is-invalid');

        const input = document.createElement('input');
        input.type = 'text';
        input.className = 'form-control paciente-search-input';
        input.placeholder = 'Escriba nombre o cédula para buscar...';
        input.autocomplete = 'off';
        input.setAttribute('data-paciente-search', '1');
        wrap.appendChild(input);

        const dropdown = document.createElement('div');
        dropdown.className = 'paciente-search-dropdown list-group position-absolute w-100 shadow-sm';
        dropdown.style.cssText = 'z-index:1050; max-height:260px; overflow-y:auto; display:none;';
        wrap.appendChild(dropdown);

        const datos = opciones.map(extraerDatos);
        let indiceActivo = -1;

        function cerrar() {
            dropdown.style.display = 'none';
            dropdown.innerHTML = '';
            indiceActivo = -1;
        }

        function seleccionar(opt) {
            select.value = opt.value;
            input.value = opt.label;
            input.classList.remove('is-invalid');
            select.dispatchEvent(new Event('change', { bubbles: true }));
            input.dispatchEvent(new Event('change', { bubbles: true }));
            cerrar();
        }

        function render(resultados) {
            dropdown.innerHTML = '';
            if (!resultados.length) {
                const item = document.createElement('div');
                item.className = 'list-group-item text-muted small';
                item.textContent = 'Sin resultados';
                dropdown.appendChild(item);
            } else {
                resultados.slice(0, 30).forEach(d => {
                    const item = document.createElement('button');
                    item.type = 'button';
                    item.className = 'list-group-item list-group-item-action small';
                    item.textContent = d.label;
                    item.addEventListener('mousedown', function (e) {
                        e.preventDefault();
                        seleccionar(d);
                    });
                    dropdown.appendChild(item);
                });
            }
            dropdown.style.display = 'block';
            indiceActivo = -1;
        }

        input.addEventListener('input', function () {
            const q = norm(this.value.trim());
            if (!q) {
                // texto vacío -> limpiar selección
                if (select.value) {
                    select.value = '';
                    select.dispatchEvent(new Event('change', { bubbles: true }));
                }
                cerrar();
                return;
            }
            const tokens = q.split(/\s+/);
            const resultados = datos.filter(d => tokens.every(t => d.busqueda.includes(t)));
            render(resultados);
        });

        input.addEventListener('focus', function () {
            if (this.value.trim()) {
                const q = norm(this.value.trim());
                const tokens = q.split(/\s+/);
                render(datos.filter(d => tokens.every(t => d.busqueda.includes(t))));
            }
        });

        input.addEventListener('keydown', function (e) {
            const items = dropdown.querySelectorAll('.list-group-item-action');
            if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
                e.preventDefault();
                if (!items.length) return;
                indiceActivo = e.key === 'ArrowDown'
                    ? (indiceActivo + 1) % items.length
                    : (indiceActivo - 1 + items.length) % items.length;
                items.forEach((it, i) => it.classList.toggle('active', i === indiceActivo));
                items[indiceActivo].scrollIntoView({ block: 'nearest' });
            } else if (e.key === 'Enter' && indiceActivo >= 0 && items[indiceActivo]) {
                e.preventDefault();
                // busca el dato correspondiente por índice visible
                const visibles = [...dropdown.querySelectorAll('.list-group-item-action')];
                const idx = visibles.indexOf(items[indiceActivo]);
                const q = norm(input.value.trim());
                const tokens = q.split(/\s+/);
                const resultados = datos.filter(d => tokens.every(t => d.busqueda.includes(t))).slice(0, 30);
                if (resultados[idx]) seleccionar(resultados[idx]);
            } else if (e.key === 'Escape') {
                cerrar();
            }
        });

        document.addEventListener('click', function (e) {
            if (!wrap.contains(e.target)) cerrar();
        });

        // Si el select ya tiene valor (edición), mostrarlo en el input
        if (select.value) {
            const actual = datos.find(d => d.value === select.value);
            if (actual) input.value = actual.label;
        }

        // Validación al enviar: el input debe corresponder a una opción elegida
        input.required = eraRequerido;
        const form = select.closest('form');
        if (form) {
            form.addEventListener('submit', function (e) {
                const hayTexto = input.value.trim() !== '';
                const haySeleccion = select.value !== '';
                if (hayTexto && !haySeleccion) {
                    e.preventDefault();
                    e.stopPropagation();
                    input.classList.add('is-invalid');
                    alert('Seleccione un paciente de la lista desplegable.');
                    input.focus();
                }
            }, true);
        }
    }

    function escanear() {
        document.querySelectorAll('select[name="paciente_id"]').forEach(mejorarSelect);
    }

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', escanear);
    } else {
        escanear();
    }

    // Selects dentro de modales que se crean después
    const observer = new MutationObserver(function (mutations) {
        for (const m of mutations) {
            m.addedNodes.forEach(function (node) {
                if (node.nodeType !== 1) return;
                if (node.matches && node.matches('select[name="paciente_id"]')) mejorarSelect(node);
                if (node.querySelectorAll) node.querySelectorAll('select[name="paciente_id"]').forEach(mejorarSelect);
            });
        }
    });
    observer.observe(document.body, { childList: true, subtree: true });
})();
