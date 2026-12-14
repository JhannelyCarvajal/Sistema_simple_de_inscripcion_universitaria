const state = {
  token: localStorage.getItem('siu_token'),
  user: JSON.parse(localStorage.getItem('siu_user') || 'null'),
  section: null,
  materiaId: null,
  carreraId: null,
  grupoId: null,
};

const $ = (s) => document.querySelector(s);
const esc = (v) => String(v ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

async function api(path, options = {}) {
  const headers = { ...(options.headers || {}) };
  if (options.body) headers['Content-Type'] = 'application/json';
  if (state.token) headers['Authorization'] = `Bearer ${state.token}`;
  const res = await fetch('/api' + path, { ...options, headers, body: options.body ? JSON.stringify(options.body) : undefined });
  let data;
  try { data = await res.json(); } catch { data = { detail: await res.text() }; }
  if (!res.ok) {
    const mensaje = data.detail || `Error ${res.status}`;
    mostrarErrorEnVivo(mensaje);
    throw new Error(mensaje);
  }
  limpiarErrorEnVivo();
  return data;
}

function mostrarErrorEnVivo(mensaje) {
  const destino = $('#live-error');
  if (!destino) return;
  destino.textContent = mensaje;
  destino.classList.add('visible');
}

function limpiarErrorEnVivo() {
  const destino = $('#live-error');
  if (!destino) return;
  destino.textContent = '';
  destino.classList.remove('visible');
}

function toast(mensaje) {
  document.querySelectorAll('.toast').forEach((t) => t.remove());
  const el = document.createElement('div');
  el.className = 'toast';
  el.textContent = mensaje;
  document.body.appendChild(el);
  setTimeout(() => el.remove(), 3500);
}

function errorEn(destino, error) {
  destino.textContent = error.message || String(error);
}

const RE_EMAIL = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
const SOLO_LETRAS = /^[A-Za-zÁÉÍÓÚáéíóúÑñÜü '-]+$/;
const SOLO_LETRAS_BAD = /[^A-Za-zÁÉÍÓÚáéíóúÑñÜü '-]/g;
const SOLO_CODIGO = /^[A-Za-z0-9_-]+$/;
const SOLO_CODIGO_BAD = /[^A-Za-z0-9_-]/g;
const SOLO_DIGITOS = /^\d+$/;
const SOLO_DIGITOS_BAD = /\D/g;
const MSG_LETRAS = 'Solo se permiten letras, espacios, guiones y apóstrofos';
const MSG_CODIGO = 'Solo letras, números, guiones y guiones bajos';
const MSG_DIGITOS = 'Solo se permiten números';

function validarControl(campo, control, form) {
  const valor = control.value;
  if (campo.required !== false && String(valor).trim() === '') return 'Este campo es obligatorio';
  if (String(valor).trim() === '') return '';
  if (campo.type === 'email' && !RE_EMAIL.test(valor)) return 'Correo electrónico inválido';
  if (campo.type === 'number') {
    const n = Number(valor);
    if (Number.isNaN(n)) return 'Debe ser un número';
    if (campo.integer && !Number.isInteger(n)) return 'Debe ser un número entero';
    if (campo.min !== undefined && n < campo.min) return `El valor mínimo es ${campo.min}`;
    if (campo.max !== undefined && n > campo.max) return `El valor máximo es ${campo.max}`;
  }
  if (campo.patron && !campo.patron.test(valor)) return campo.mensajePatron || 'Formato inválido';
  if (campo.minLength && String(valor).length < campo.minLength) return `Mínimo ${campo.minLength} caracteres`;
  if (campo.maxLength && String(valor).length > campo.maxLength) return `Máximo ${campo.maxLength} caracteres`;
  if (campo.validar) return campo.validar(valor, form, control) || '';
  return '';
}

function validarFechasPeriodo(form) {
  const ini = form.elements.fecha_inicio?.value;
  const fin = form.elements.fecha_fin?.value;
  const iini = form.elements.inscripcion_inicio?.value;
  const ifin = form.elements.inscripcion_fin?.value;
  if (ini && fin && fin <= ini) return 'La fecha de fin debe ser posterior al inicio';
  if (iini && ifin && ifin < iini) return 'El fin de inscripciones no puede ser menor al inicio';
  return '';
}

function validarHora(form) {
  const ini = form.elements.hora_inicio?.value;
  const fin = form.elements.hora_fin?.value;
  if (ini && fin && fin <= ini) return 'La hora de fin debe ser posterior a la de inicio';
  return '';
}

function validarCupo(valor, form) {
  const opcion = form.elements.aula_id?.selectedOptions[0];
  const capacidad = opcion?.dataset.capacidad;
  if (capacidad && Number(valor) > Number(capacidad)) return `El cupo no puede superar la capacidad del aula (${capacidad})`;
  return '';
}

function validarNacimiento(valor) {
  const ayer = new Date();
  ayer.setDate(ayer.getDate() - 1);
  if (valor >= ayer.toISOString().slice(0, 10)) return 'La fecha de nacimiento debe ser anterior a hoy';
  return '';
}

const MENUS = {
  administrador: [
    ['dashboard', 'Dashboard'], ['facultades', 'Facultades'], ['carreras', 'Carreras'],
    ['materias', 'Materias'], ['plan', 'Plan de estudios'], ['periodos', 'Periodos'],
    ['aulas', 'Aulas'], ['grupos', 'Grupos y horarios'], ['estudiantes', 'Estudiantes'],
    ['docentes', 'Docentes'], ['reportes', 'Reportes'], ['auditoria', 'Auditoría'],
  ],
  estudiante: [['inicio', 'Inicio'], ['oferta', 'Oferta de materias'], ['horario', 'Mi horario'], ['inscripciones', 'Mis inscripciones'], ['historial', 'Historial académico']],
  docente: [['grupos-docente', 'Mis grupos'], ['inscritos-docente', 'Inscritos y notas'], ['horario-docente', 'Mi horario']],
};

const CAMPOS = {
  facultades: [{ name: 'nombre', label: 'Nombre', patron: SOLO_LETRAS, sanitizar: SOLO_LETRAS_BAD, mensajePatron: MSG_LETRAS }],
  carreras: [
    { name: 'facultad_id', label: 'Facultad', type: 'select', options: () => api('/facultades').then((x) => x.map((f) => ({ value: f.id, label: f.nombre }))) },
    { name: 'nombre', label: 'Nombre', minLength: 2, patron: SOLO_LETRAS, sanitizar: SOLO_LETRAS_BAD, mensajePatron: MSG_LETRAS },
    { name: 'duracion_semestres', label: 'Duración (semestres)', type: 'number', min: 1, max: 20, integer: true },
  ],
  materias: [
    { name: 'codigo', label: 'Código', minLength: 2, maxLength: 20, patron: SOLO_CODIGO, sanitizar: SOLO_CODIGO_BAD, mensajePatron: MSG_CODIGO },
    { name: 'nombre', label: 'Nombre', minLength: 2, patron: SOLO_LETRAS, sanitizar: SOLO_LETRAS_BAD, mensajePatron: MSG_LETRAS },
    { name: 'creditos', label: 'Créditos', type: 'number', min: 1, max: 30, integer: true },
  ],
  aulas: [
    { name: 'nombre', label: 'Nombre', minLength: 1, patron: SOLO_CODIGO, sanitizar: SOLO_CODIGO_BAD, mensajePatron: MSG_CODIGO },
    { name: 'capacidad', label: 'Capacidad', type: 'number', min: 1, integer: true },
  ],
  periodos: [
    { name: 'nombre', label: 'Nombre', minLength: 3, patron: SOLO_CODIGO, sanitizar: SOLO_CODIGO_BAD, mensajePatron: MSG_CODIGO },
    { name: 'fecha_inicio', label: 'Inicio del periodo', type: 'date' },
    { name: 'fecha_fin', label: 'Fin del periodo', type: 'date', validar: (_, form) => validarFechasPeriodo(form) },
    { name: 'inscripcion_inicio', label: 'Inicio de inscripciones', type: 'date' },
    { name: 'inscripcion_fin', label: 'Fin de inscripciones', type: 'date', validar: (_, form) => validarFechasPeriodo(form) },
  ],
  estudiantes: [
    { name: 'codigo', label: 'Código', minLength: 2, patron: SOLO_CODIGO, sanitizar: SOLO_CODIGO_BAD, mensajePatron: MSG_CODIGO },
    { name: 'cedula', label: 'Cédula', minLength: 2, patron: SOLO_DIGITOS, sanitizar: SOLO_DIGITOS_BAD, mensajePatron: MSG_DIGITOS },
    { name: 'nombres', label: 'Nombres', minLength: 2, patron: SOLO_LETRAS, sanitizar: SOLO_LETRAS_BAD, mensajePatron: MSG_LETRAS },
    { name: 'apellidos', label: 'Apellidos', minLength: 2, patron: SOLO_LETRAS, sanitizar: SOLO_LETRAS_BAD, mensajePatron: MSG_LETRAS },
    { name: 'email', label: 'Correo', type: 'email', soloCrear: true },
    { name: 'password', label: 'Contraseña temporal (opcional)', type: 'password', soloCrear: true, required: false, minLength: 8 },
    { name: 'carrera_id', label: 'Carrera', type: 'select', options: () => api('/carreras').then((x) => x.map((f) => ({ value: f.id, label: f.nombre }))) },
    { name: 'telefono', label: 'Teléfono', required: false, patron: SOLO_DIGITOS, sanitizar: SOLO_DIGITOS_BAD, mensajePatron: MSG_DIGITOS },
    { name: 'fecha_nacimiento', label: 'Fecha de nacimiento', type: 'date', required: false, validar: validarNacimiento },
  ],
  docentes: [
    { name: 'cedula', label: 'Cédula', minLength: 2, patron: SOLO_DIGITOS, sanitizar: SOLO_DIGITOS_BAD, mensajePatron: MSG_DIGITOS },
    { name: 'nombres', label: 'Nombres', minLength: 2, patron: SOLO_LETRAS, sanitizar: SOLO_LETRAS_BAD, mensajePatron: MSG_LETRAS },
    { name: 'apellidos', label: 'Apellidos', minLength: 2, patron: SOLO_LETRAS, sanitizar: SOLO_LETRAS_BAD, mensajePatron: MSG_LETRAS },
    { name: 'especialidad', label: 'Especialidad', required: false, patron: SOLO_LETRAS, sanitizar: SOLO_LETRAS_BAD, mensajePatron: MSG_LETRAS },
    { name: 'email', label: 'Correo', type: 'email', soloCrear: true },
    { name: 'password', label: 'Contraseña temporal (opcional)', type: 'password', soloCrear: true, required: false, minLength: 8 },
  ],
  grupos: [
    { name: 'materia_id', label: 'Materia', type: 'select', options: () => api('/materias').then((x) => x.map((f) => ({ value: f.id, label: `${f.codigo} - ${f.nombre}` }))) },
    { name: 'periodo_id', label: 'Periodo', type: 'select', options: () => api('/periodos').then((x) => x.map((f) => ({ value: f.id, label: f.nombre }))) },
    { name: 'docente_id', label: 'Docente', type: 'select', required: false, options: () => api('/docentes').then((x) => [{ value: '', label: 'Sin docente' }, ...x.map((f) => ({ value: f.id, label: `${f.nombres} ${f.apellidos}` }))]) },
    { name: 'aula_id', label: 'Aula', type: 'select', required: false, options: () => api('/aulas').then((x) => [{ value: '', label: 'Sin aula' }, ...x.map((f) => ({ value: f.id, label: `${f.nombre} (${f.capacidad})`, extra: `data-capacidad="${f.capacidad}"` }))]) },
    { name: 'paralelo', label: 'Paralelo', minLength: 1, maxLength: 5, patron: SOLO_CODIGO, sanitizar: SOLO_CODIGO_BAD, mensajePatron: MSG_CODIGO },
    { name: 'cupo_maximo', label: 'Cupo máximo', type: 'number', min: 1, integer: true, validar: validarCupo },
  ],
};

const COLUMNAS = {
  facultades: [{ key: 'id', label: 'ID' }, { key: 'nombre', label: 'Nombre' }],
  carreras: [{ key: 'id', label: 'ID' }, { key: 'nombre', label: 'Carrera' }, { key: 'facultad', label: 'Facultad' }, { key: 'duracion_semestres', label: 'Semestres' }],
  materias: [{ key: 'codigo', label: 'Código' }, { key: 'nombre', label: 'Materia' }, { key: 'creditos', label: 'Créditos' }],
  aulas: [{ key: 'nombre', label: 'Aula' }, { key: 'capacidad', label: 'Capacidad' }],
  periodos: [{ key: 'nombre', label: 'Periodo' }, { key: 'fecha_inicio', label: 'Inicio' }, { key: 'fecha_fin', label: 'Fin' }, { key: 'inscripcion_fin', label: 'Inscripciones hasta' }, { key: 'activo', label: 'Activo', render: (v) => v ? 'Sí' : 'No' }],
  estudiantes: [{ key: 'codigo', label: 'Código' }, { key: 'cedula', label: 'Cédula' }, { key: 'nombres', label: 'Nombres' }, { key: 'apellidos', label: 'Apellidos' }, { key: 'carrera', label: 'Carrera' }, { key: 'estado', label: 'Estado' }],
  docentes: [{ key: 'cedula', label: 'Cédula' }, { key: 'nombres', label: 'Nombres' }, { key: 'apellidos', label: 'Apellidos' }, { key: 'especialidad', label: 'Especialidad' }, { key: 'email', label: 'Correo' }],
};

function tabla(columnas, filas, acciones = () => '') {
  if (!filas.length) return '<p class="muted">No hay registros.</p>';
  return `<div class="table-wrap"><table><thead><tr>${columnas.map((c) => `<th>${esc(c.label)}</th>`).join('')}${acciones(filas[0]) ? '<th>Acciones</th>' : ''}</tr></thead><tbody>${filas.map((f, i) => `<tr>${columnas.map((c) => `<td>${c.render ? esc(c.render(f[c.key], f)) : esc(f[c.key])}</td>`).join('')}${acciones(f, i) ? `<td><div class="row-actions">${acciones(f, i)}</div></td>` : ''}</tr>`).join('')}</tbody></table></div>`;
}

async function abrirFormulario(titulo, campos, valores, guardar) {
  $('#modal-title').textContent = titulo;
  const form = $('#modal-form');
  form.innerHTML = '';
  $('#modal-error').textContent = '';
  limpiarErrorEnVivo();
  const activos = [];

  for (const campo of campos) {
    if (valores && campo.soloCrear) continue;
    const bloque = document.createElement('div');
    bloque.className = 'campo';
    const label = document.createElement('label');
    label.textContent = campo.label;
    let control;
    if (campo.type === 'select') {
      control = document.createElement('select');
      const opciones = campo.options ? await campo.options() : [];
      control.innerHTML = '<option value="">Seleccione...</option>' + opciones.map((o) => `<option value="${esc(o.value)}" ${o.extra || ''} ${String(valores?.[campo.name] ?? '') === String(o.value) ? 'selected' : ''}>${esc(o.label)}</option>`).join('');
    } else {
      control = document.createElement('input');
      control.type = campo.type || 'text';
      control.value = valores?.[campo.name] ?? '';
      if (campo.type === 'number') control.step = campo.integer ? '1' : 'any';
      if (campo.min !== undefined) control.min = campo.min;
      if (campo.max !== undefined) control.max = campo.max;
    }
    control.name = campo.name;
    control.required = campo.required !== false;
    const mensaje = document.createElement('span');
    mensaje.className = 'campo-error';
    label.appendChild(control);
    bloque.append(label, mensaje);
    form.appendChild(bloque);
    activos.push({ campo, control, mensaje });
  }

  const validarTodo = () => {
    let valido = true;
    for (const item of activos) {
      const error = validarControl(item.campo, item.control, form);
      item.mensaje.textContent = error;
      item.control.classList.toggle('invalido', Boolean(error));
      if (error) valido = false;
    }
    $('#modal-save').disabled = !valido;
    return valido;
  };

  for (const item of activos) {
    const alCambiar = () => {
      if (item.campo.sanitizar) item.control.value = item.control.value.replace(item.campo.sanitizar, '');
      validarTodo();
    };
    item.control.addEventListener('input', alCambiar);
    item.control.addEventListener('change', alCambiar);
  }
  validarTodo();

  state.modalSubmit = async () => {
    if (!validarTodo()) return;
    const datos = {};
    for (const campo of campos) {
      if (valores && campo.soloCrear) continue;
      const el = form.elements[campo.name];
      if (!el) continue;
      let v = el.value;
      if (v === '' && campo.required === false) v = null;
      else if (campo.type === 'number' || (campo.type === 'select' && /_id$/.test(campo.name))) v = v === '' ? null : Number(v);
      datos[campo.name] = v;
    }
    $('#modal-save').disabled = true;
    try { await guardar(datos); cerrarModal(); } catch (e) { errorEn($('#modal-error'), e); $('#modal-save').disabled = false; }
  };
  $('#modal').classList.remove('hidden');
}

function cerrarModal() { $('#modal').classList.add('hidden'); }

function footerResumen(datos) {
  if (!datos) return '';
  if (datos.promedio !== undefined) {
    return `<div class="grid stats"><div class="stat"><div class="num">${esc(datos.promedio ?? '—')}</div><div class="lbl">Promedio</div></div><div class="stat"><div class="num">${esc(datos.creditos_aprobados)}</div><div class="lbl">Créditos aprobados</div></div><div class="stat"><div class="num">${Math.round(datos.avance * 100)}%</div><div class="lbl">Avance del plan</div></div></div>`;
  }
  return `<div class="grid stats"><div class="stat"><div class="num">${esc(datos.estudiantes_activos)}</div><div class="lbl">Estudiantes activos</div></div><div class="stat"><div class="num">${esc(datos.docentes)}</div><div class="lbl">Docentes</div></div><div class="stat"><div class="num">${esc(datos.grupos_periodo_activo)}</div><div class="lbl">Grupos del periodo</div></div><div class="stat"><div class="num">${esc(datos.inscripciones_activas)}</div><div class="lbl">Inscripciones activas</div></div><div class="stat"><div class="num">${esc(datos.grupos_llenos)}</div><div class="lbl">Grupos llenos</div></div></div>`;
}

async function render() {
  const sec = state.section;
  const root = $('#content');
  switch (sec) {
    case 'dashboard': root.innerHTML = '<h2>Dashboard</h2>' + footerResumen(await api('/admin/dashboard')); break;
    case 'inicio': await renderInicio(); break;
    case 'oferta': await renderOferta(); break;
    case 'horario': await renderHorario(false); break;
    case 'horario-docente': await renderHorario(true); break;
    case 'inscripciones': await renderInscripciones(); break;
    case 'historial': await renderHistorial(); break;
    case 'grupos-docente': await renderGruposDocente(); break;
    case 'inscritos-docente': await renderInscritosDocente(); break;
    case 'plan': await renderPlan(); break;
    case 'prerrequisitos': await renderPrerrequisitos(); break;
    case 'grupos': await renderGrupos(); break;
    case 'horarios-grupo': await renderHorariosGrupo(); break;
    case 'inscritos-grupo': await renderInscritosGrupo(); break;
    case 'reportes': await renderReportes(); break;
    case 'auditoria': await renderAuditoria(); break;
    default: await renderCrud(sec); break;
  }
}

async function renderCrud(clave) {
  const root = $('#content');
  root.innerHTML = `<h2>${esc(MENUS[state.user.rol].find((m) => m[0] === clave)?.[1] || clave)}</h2>
    <div class="toolbar"><input id="buscar" placeholder="Buscar..."><button id="nuevo" class="primary">Nuevo</button></div><div id="listado">Cargando...</div>`;
  const cargar = async () => {
    const q = $('#buscar')?.value || '';
    const path = `/${clave}${q ? '?q=' + encodeURIComponent(q) : ''}`;
    const filas = await api(path);
    const acciones = (f) => {
      let html = `<button data-acc="editar" data-id="${f.id}">Editar</button><button class="danger" data-acc="borrar" data-id="${f.id}">Eliminar</button>`;
      if (clave === 'periodos') html += `<button data-acc="activar" data-id="${f.id}" ${f.activo ? 'disabled' : ''}>Activar</button>`;
      if (clave === 'materias') html += `<button data-acc="prereq" data-id="${f.id}">Prerrequisitos</button>`;
      if (clave === 'estudiantes' || clave === 'docentes') html += `<button data-acc="reset" data-id="${f.usuario_id}">Reset contraseña</button>`;
      if (clave === 'estudiantes') html += `<button data-acc="estado" data-id="${f.id}">Cambiar estado</button>`;
      return html;
    };
    $('#listado').innerHTML = tabla(COLUMNAS[clave], filas, acciones);
    $('#listado').querySelectorAll('button[data-acc]').forEach((b) => b.onclick = async () => {
      const acc = b.dataset.acc, id = Number(b.dataset.id);
      if (acc === 'editar') {
        const fila = filas.find((x) => x.id === id);
        await abrirFormulario(`Editar ${clave}`, CAMPOS[clave], fila, async (datos) => { await api(`/${clave}/${id}`, { method: 'PUT', body: datos }); toast('Guardado'); render(); });
      } else if (acc === 'borrar') {
        if (!confirm('¿Eliminar este registro?')) return;
        try { await api(`/${clave}/${id}`, { method: 'DELETE' }); toast('Eliminado'); cargar(); } catch (e) { toast(e.message); }
      } else if (acc === 'activar') {
        try { await api(`/periodos/${id}/activar`, { method: 'POST' }); toast('Periodo activado'); cargar(); } catch (e) { toast(e.message); }
      } else if (acc === 'prereq') {
        state.materiaId = id; state.section = 'prerrequisitos'; navegar();
      } else if (acc === 'reset') {
        await abrirFormulario('Restablecer contraseña', [{ name: 'nueva', label: 'Nueva contraseña (mín. 8)', type: 'password', minLength: 8 }], null, async (d) => { await api(`/usuarios/${id}/reset-password`, { method: 'POST', body: d }); toast('Contraseña restablecida'); });
      } else if (acc === 'estado') {
        await abrirFormulario('Cambiar estado', [{ name: 'estado', label: 'Estado', type: 'select', options: async () => ['activo', 'inactivo', 'egresado'].map((v) => ({ value: v, label: v })) }], null, async (d) => { await api(`/estudiantes/${id}/estado`, { method: 'PATCH', body: d }); toast('Estado actualizado'); cargar(); });
      }
    });
  };
  $('#buscar').oninput = () => cargar();
  $('#nuevo').onclick = async () => abrirFormulario(`Nuevo ${clave}`, CAMPOS[clave], null, async (datos) => { await api(`/${clave}`, { method: 'POST', body: datos }); toast('Creado'); cargar(); });
  await cargar();
}

async function renderPlan() {
  const root = $('#content');
  const carreras = await api('/carreras');
  if (!state.carreraId && carreras.length) state.carreraId = carreras[0].id;
  root.innerHTML = `<h2>Plan de estudios</h2><div class="toolbar"><select id="carrera">${carreras.map((c) => `<option value="${c.id}" ${c.id == state.carreraId ? 'selected' : ''}>${esc(c.nombre)}</option>`).join('')}</select><button id="agregar" class="primary">Agregar materia</button></div><div id="plan"></div>`;
  const cargar = async () => {
    const plan = await api(`/carreras/${state.carreraId}/plan`);
    $('#plan').innerHTML = plan.length ? plan.map((g) => `<div class="card" style="margin-bottom:12px"><h3>Semestre ${g.semestre}</h3>${tabla([{ key: 'codigo', label: 'Código' }, { key: 'nombre', label: 'Materia' }, { key: 'creditos', label: 'Créditos' }], g.materias, (m) => `<button class="danger" data-id="${m.id}">Quitar</button>`)}</div>`).join('') : '<p class="muted">Sin materias asignadas.</p>';
    $('#plan').querySelectorAll('button[data-id]').forEach((b) => b.onclick = async () => { try { await api(`/carreras/${state.carreraId}/plan/${b.dataset.id}`, { method: 'DELETE' }); cargar(); } catch (e) { toast(e.message); } });
  };
  $('#carrera').onchange = (e) => { state.carreraId = Number(e.target.value); cargar(); };
  $('#agregar').onclick = async () => {
    await abrirFormulario('Agregar materia al plan', [
      { name: 'materia_id', label: 'Materia', type: 'select', options: () => api('/materias').then((x) => x.map((m) => ({ value: m.id, label: `${m.codigo} - ${m.nombre}` }))) },
      { name: 'semestre', label: 'Semestre', type: 'number', min: 1, max: 12, integer: true },
    ], null, async (d) => { await api(`/carreras/${state.carreraId}/plan`, { method: 'POST', body: d }); toast('Agregada'); cargar(); });
  };
  await cargar();
}

async function renderPrerrequisitos() {
  const root = $('#content');
  const materia = (await api('/materias')).find((m) => m.id === state.materiaId);
  root.innerHTML = `<h2>Prerrequisitos de ${esc(materia?.codigo || '')}</h2><div class="toolbar"><button id="agregar" class="primary">Agregar prerrequisito</button></div><div id="lista"></div>`;
  const cargar = async () => {
    const filas = await api(`/materias/${state.materiaId}/prerrequisitos`);
    $('#lista').innerHTML = tabla([{ key: 'codigo', label: 'Código' }, { key: 'nombre', label: 'Materia' }, { key: 'creditos', label: 'Créditos' }], filas, (m) => `<button class="danger" data-id="${m.id}">Quitar</button>`);
    $('#lista').querySelectorAll('button').forEach((b) => b.onclick = async () => { try { await api(`/materias/${state.materiaId}/prerrequisitos/${b.dataset.id}`, { method: 'DELETE' }); cargar(); } catch (e) { toast(e.message); } });
  };
  $('#agregar').onclick = async () => abrirFormulario('Agregar prerrequisito', [
    { name: 'prerrequisito_id', label: 'Materia prerrequisito', type: 'select', options: () => api('/materias').then((x) => x.map((m) => ({ value: m.id, label: `${m.codigo} - ${m.nombre}` }))) },
  ], null, async (d) => { await api(`/materias/${state.materiaId}/prerrequisitos`, { method: 'POST', body: d }); toast('Agregado'); cargar(); });
  await cargar();
}

async function renderGrupos() {
  const root = $('#content');
  root.innerHTML = `<h2>Grupos</h2><div class="toolbar"><select id="periodo"><option value="">Todos los periodos</option></select><button id="nuevo" class="primary">Nuevo grupo</button></div><div id="lista"></div>`;
  const periodos = await api('/periodos');
  $('#periodo').innerHTML += periodos.map((p) => `<option value="${p.id}" ${p.activo ? 'selected' : ''}>${esc(p.nombre)}</option>`).join('');
  const cargar = async () => {
    const id = $('#periodo').value;
    const filas = await api(`/grupos${id ? '?periodo_id=' + id : ''}`);
    const cols = [
      { key: 'materia_codigo', label: 'Código' }, { key: 'materia', label: 'Materia' },
      { key: 'paralelo', label: 'Paralelo' }, { key: 'periodo', label: 'Periodo' },
      { key: 'docente', label: 'Docente' }, { key: 'aula', label: 'Aula' },
      { key: 'inscritos', label: 'Inscritos' }, { key: 'cupos_disponibles', label: 'Disponibles' },
    ];
    $('#lista').innerHTML = tabla(cols, filas, (g) => `<button data-acc="horarios" data-id="${g.id}">Horarios</button><button data-acc="inscritos" data-id="${g.id}">Inscritos</button><button data-acc="editar" data-id="${g.id}">Editar</button><button class="danger" data-acc="borrar" data-id="${g.id}">Eliminar</button>`);
    $('#lista').querySelectorAll('button[data-acc]').forEach((b) => b.onclick = async () => {
      const id = Number(b.dataset.id), acc = b.dataset.acc;
      if (acc === 'horarios') { state.grupoId = id; state.section = 'horarios-grupo'; navegar(); }
      else if (acc === 'inscritos') { state.grupoId = id; state.section = 'inscritos-grupo'; navegar(); }
      else if (acc === 'editar') {
        const fila = filas.find((x) => x.id === id);
        await abrirFormulario('Editar grupo', CAMPOS.grupos, fila, async (d) => { await api(`/grupos/${id}`, { method: 'PUT', body: d }); toast('Guardado'); cargar(); });
      } else if (acc === 'borrar') {
        if (!confirm('¿Eliminar grupo?')) return;
        try { await api(`/grupos/${id}`, { method: 'DELETE' }); cargar(); } catch (e) { toast(e.message); }
      }
    });
  };
  $('#periodo').onchange = cargar;
  $('#nuevo').onclick = async () => abrirFormulario('Nuevo grupo', CAMPOS.grupos, null, async (d) => { await api('/grupos', { method: 'POST', body: d }); toast('Creado'); cargar(); });
  await cargar();
}

async function renderHorariosGrupo() {
  const root = $('#content');
  root.innerHTML = `<h2>Horarios del grupo ${state.grupoId}</h2><div class="toolbar"><button id="agregar" class="primary">Agregar bloque</button></div><div id="lista"></div>`;
  const cargar = async () => {
    const filas = await api(`/grupos/${state.grupoId}/horarios`);
    const dias = ['', 'Lunes', 'Martes', 'Miércoles', 'Jueves', 'Viernes', 'Sábado', 'Domingo'];
    const cols = [{ key: 'dia_semana', label: 'Día', render: (v) => dias[v] }, { key: 'hora_inicio', label: 'Desde' }, { key: 'hora_fin', label: 'Hasta' }];
    $('#lista').innerHTML = tabla(cols, filas, (h) => `<button class="danger" data-id="${h.id}">Quitar</button>`);
    $('#lista').querySelectorAll('button').forEach((b) => b.onclick = async () => { try { await api(`/grupos/${state.grupoId}/horarios/${b.dataset.id}`, { method: 'DELETE' }); cargar(); } catch (e) { toast(e.message); } });
  };
  $('#agregar').onclick = async () => abrirFormulario('Nuevo bloque', [
    { name: 'dia_semana', label: 'Día (1=Lunes, 7=Domingo)', type: 'number', min: 1, max: 7, integer: true },
    { name: 'hora_inicio', label: 'Hora inicio (08:00)', type: 'time' },
    { name: 'hora_fin', label: 'Hora fin (10:00)', type: 'time', validar: validarHora },
  ], null, async (d) => { await api(`/grupos/${state.grupoId}/horarios`, { method: 'POST', body: d }); toast('Agregado'); cargar(); });
  await cargar();
}

async function renderInscritosGrupo() {
  const root = $('#content');
  root.innerHTML = `<h2>Inscritos del grupo ${state.grupoId}</h2><div class="toolbar"><button id="inscribir" class="primary">Inscribir estudiante</button></div><div id="lista"></div>`;
  const cargar = async () => {
    const filas = await api(`/admin/grupos/${state.grupoId}/inscritos`);
    const cols = [{ key: 'codigo', label: 'Código' }, { key: 'estudiante', label: 'Estudiante' }, { key: 'cedula', label: 'Cédula' }, { key: 'estado', label: 'Estado' }, { key: 'nota_final', label: 'Nota' }];
    $('#lista').innerHTML = tabla(cols, filas, (f) => `<button class="danger" data-id="${f.inscripcion_id}" ${f.puede_retirar ? '' : 'disabled title="No se puede retirar: ya calificada o periodo terminado"'}>Retirar</button>`);
    $('#lista').querySelectorAll('button').forEach((b) => b.onclick = async () => { try { await api(`/admin/inscripciones/${b.dataset.id}/retirar`, { method: 'PATCH' }); cargar(); } catch (e) { toast(e.message); } });
  };
  $('#inscribir').onclick = async () => abrirFormulario('Inscribir manualmente', [
    { name: 'estudiante_id', label: 'Estudiante', type: 'select', options: () => api('/estudiantes').then((x) => x.map((e) => ({ value: e.id, label: `${e.codigo} - ${e.nombres} ${e.apellidos}` }))) },
  ], null, async (d) => { await api('/admin/inscripciones', { method: 'POST', body: { estudiante_id: d.estudiante_id, grupo_id: state.grupoId } }); toast('Inscrito'); cargar(); });
  await cargar();
}

async function renderInicio() {
  const r = await api('/estudiante/resumen');
  const p = r.periodo;
  $('#content').innerHTML = `<h2>Inicio</h2>${p ? `<div class="grid stats"><div class="stat"><div class="num">${esc(p.nombre)}</div><div class="lbl">Periodo activo</div></div><div class="stat"><div class="num">${esc(r.creditos_inscritos)}/${esc(r.max_creditos)}</div><div class="lbl">Créditos inscritos</div></div><div class="stat"><div class="num">${esc(r.materias_inscritas)}</div><div class="lbl">Materias inscritas</div></div></div><div class="card" style="margin-top:16px"><h3>Inscripciones ${r.inscripciones_abiertas ? 'abiertas' : 'cerradas'}</h3><p class="muted">Del ${esc(r.fecha_inicio)} al ${esc(r.fecha_fin)}</p>${r.inscripciones_abiertas ? '<button class="primary" id="ir">Ver oferta</button>' : ''}</div>` : '<p class="muted">No hay periodo activo.</p>'}`;
  if (r.inscripciones_abiertas) $('#ir').onclick = irOferta;
}

function irOferta() { state.section = 'oferta'; navegar(); }

async function renderOferta() {
  const root = $('#content');
  root.innerHTML = `<h2>Oferta de materias</h2><div class="toolbar"><select id="semestre"><option value="">Todos los semestres</option>${Array.from({ length: 12 }, (_, i) => `<option value="${i + 1}" ${state.semestre == i + 1 ? 'selected' : ''}>Semestre ${i + 1}</option>`).join('')}</select><input id="q" placeholder="Buscar materia" value="${esc(state.q || '')}"></div><div class="oferta" id="oferta"></div>`;
  const cargar = async () => {
    const params = new URLSearchParams();
    if ($('#semestre').value) params.set('semestre', $('#semestre').value);
    if ($('#q').value) params.set('q', $('#q').value);
    state.semestre = $('#semestre').value; state.q = $('#q').value;
    const filas = await api('/estudiante/oferta' + (params.toString() ? '?' + params : ''));
    $('#oferta').innerHTML = filas.length ? filas.map((g) => {
      const dias = ['', 'Lunes', 'Martes', 'Miércoles', 'Jueves', 'Viernes', 'Sábado', 'Domingo'];
      const razones = g.razones.map((r) => `<span class="chip bad">${esc(r)}</span>`).join('');
      return `<div class="materia"><div class="code">${esc(g.materia_codigo)} · Sem. ${esc(g.semestre)} · ${esc(g.creditos)} créditos</div><h3>${esc(g.materia)}</h3><p class="muted">Paralelo ${esc(g.paralelo)} · ${esc(g.docente || 'Sin docente')} · ${esc(g.aula || 'Sin aula')}</p>
      <div>${g.horarios.map((h) => `<span class="chip">${esc(dias[h.dia_semana])} ${esc(h.hora_inicio)}-${esc(h.hora_fin)}</span>`).join('')}</div>
      <p><span class="chip ${g.cupos_disponibles > 0 ? 'ok' : 'bad'}">${esc(g.cupos_disponibles)} cupos libres</span>${g.ya_inscrito ? '<span class="chip ok">Ya inscrito</span>' : ''}${g.ya_aprobada ? '<span class="chip ok">Aprobada</span>' : ''}</p>
      <div>${razones}</div><button class="primary" data-id="${g.grupo_id}" ${g.puede_inscribirse ? '' : 'disabled'}>Inscribirme</button></div>`;
    }).join('') : '<p class="muted">No hay grupos ofertados para tu carrera.</p>';
    $('#oferta').querySelectorAll('button[data-id]').forEach((b) => b.onclick = async () => {
      try { await api('/estudiante/inscripciones', { method: 'POST', body: { grupo_id: Number(b.dataset.id) } }); toast('Inscripción registrada'); cargar(); } catch (e) { toast(e.message); }
    });
  };
  $('#semestre').onchange = cargar;
  $('#q').oninput = cargar;
  await cargar();
}

function grillaHorario(bloques) {
  const dias = ['Hora', 'Lunes', 'Martes', 'Miércoles', 'Jueves', 'Viernes', 'Sábado', 'Domingo'];
  const horas = ['07:00', '08:00', '09:00', '10:00', '11:00', '12:00', '13:00', '14:00', '15:00', '16:00', '17:00', '18:00', '19:00', '20:00', '21:00'];
  let html = `<div class="horario-scroll"><div class="horario-grid">${dias.map((d) => `<div class="head">${d}</div>`).join('')}`;
  for (const h of horas) {
    html += `<div class="head">${h}</div>`;
    for (let dia = 1; dia <= 7; dia++) {
      const b = bloques.find((x) => Number(x.dia_semana) === dia && x.hora_inicio.slice(0, 2) <= h && x.hora_fin.slice(0, 2) > h);
      html += b ? `<div class="bloque">${esc(b.materia_codigo || b.materia)}<br>${esc(b.paralelo)}<br>${esc(b.hora_inicio)}-${esc(b.hora_fin)}</div>` : '<div></div>';
    }
  }
  return html + '</div></div>';
}

async function renderHorario(docente) {
  const bloques = await api(docente ? '/docente/horario' : '/estudiante/horario');
  $('#content').innerHTML = `<h2>${docente ? 'Mi horario' : 'Mi horario semanal'}</h2>${bloques.length ? grillaHorario(bloques) : '<p class="muted">No tienes bloques de horario.</p>'}`;
}

async function renderInscripciones() {
  const filas = await api('/estudiante/inscripciones');
  const cols = [{ key: 'materia_codigo', label: 'Código' }, { key: 'materia', label: 'Materia' }, { key: 'paralelo', label: 'Paralelo' }, { key: 'docente', label: 'Docente' }, { key: 'estado', label: 'Estado' }, { key: 'nota_final', label: 'Nota' }];
  $('#content').innerHTML = '<h2>Mis inscripciones</h2>' + tabla(cols, filas, (f) => f.puede_retirar ? `<button class="danger" data-id="${f.inscripcion_id}">Retirarme</button>` : '');
  $('#content').querySelectorAll('button[data-id]').forEach((b) => b.onclick = async () => { if (!confirm('¿Retirarte de esta materia?')) return; try { await api(`/estudiante/inscripciones/${b.dataset.id}/retirar`, { method: 'PATCH' }); toast('Retiro registrado'); render(); } catch (e) { toast(e.message); } });
}

async function renderHistorial() {
  const h = await api('/estudiante/historial');
  const cols = [{ key: 'materia_codigo', label: 'Código' }, { key: 'materia', label: 'Materia' }, { key: 'creditos', label: 'Créditos' }, { key: 'estado', label: 'Estado' }, { key: 'nota_final', label: 'Nota' }];
  $('#content').innerHTML = '<h2>Historial académico</h2>' + footerResumen(h) + '<div style="margin-top:18px">' + (h.periodos.length ? h.periodos.map((p) => `<details open><summary>${esc(p.periodo)}</summary>${tabla(cols, p.inscripciones)}</details>`).join('') : '<p class="muted">Sin historial.</p>') + '</div>';
}

async function renderGruposDocente() {
  const filas = await api('/docente/grupos');
  const cols = [{ key: 'materia_codigo', label: 'Código' }, { key: 'materia', label: 'Materia' }, { key: 'periodo', label: 'Periodo' }, { key: 'paralelo', label: 'Paralelo' }, { key: 'inscritos', label: 'Inscritos' }, { key: 'cupos_disponibles', label: 'Disponibles' }];
  $('#content').innerHTML = '<h2>Mis grupos</h2>' + tabla(cols, filas, (g) => `<button data-id="${g.id}">Ver inscritos</button>`);
  $('#content').querySelectorAll('button[data-id]').forEach((b) => b.onclick = () => { state.grupoId = Number(b.dataset.id); state.section = 'inscritos-docente'; navegar(); });
}

async function renderInscritosDocente() {
  const grupos = await api('/docente/grupos');
  if (!state.grupoId && grupos.length) state.grupoId = grupos[0].id;
  const root = $('#content');
  root.innerHTML = `<h2>Inscritos y notas</h2><div class="toolbar"><select id="grupo">${grupos.map((g) => `<option value="${g.id}" ${g.id == state.grupoId ? 'selected' : ''}>${esc(g.materia_codigo)} · ${esc(g.periodo)} · ${esc(g.paralelo)}</option>`).join('')}</select><button id="guardar" class="primary">Guardar notas</button></div><div id="lista"></div>`;
  let validarNotas = () => false;
  const cargar = async () => {
    const filas = await api(`/docente/grupos/${state.grupoId}/inscritos`);
    $('#lista').innerHTML = filas.length ? `<div class="table-wrap"><table><thead><tr><th>Código</th><th>Estudiante</th><th>Estado</th><th>Nota final</th></tr></thead><tbody>${filas.map((f) => `<tr><td>${esc(f.codigo)}</td><td>${esc(f.estudiante)}</td><td>${esc(f.estado)}</td><td><input type="number" min="0" max="100" step="0.01" class="nota-input" data-id="${f.inscripcion_id}" value="${esc(f.nota_final ?? '')}"><span class="nota-error"></span></td></tr>`).join('')}</tbody></table></div>` : '<p class="muted">No hay inscritos.</p>';
    validarNotas = () => {
      const inputs = [...$('#lista').querySelectorAll('input[data-id]')];
      let valido = true;
      for (const input of inputs) {
        let error = '';
        if (input.value !== '') {
          const nota = Number(input.value);
          if (Number.isNaN(nota) || nota < 0 || nota > 100) error = 'La nota debe estar entre 0 y 100';
        }
        input.parentElement.querySelector('.nota-error').textContent = error;
        input.classList.toggle('invalido', Boolean(error));
        if (error) valido = false;
      }
      const hayNotas = inputs.some((i) => i.value !== '');
      $('#guardar').disabled = !valido || !hayNotas;
      return valido && hayNotas;
    };
    $('#lista').querySelectorAll('input[data-id]').forEach((i) => {
      i.addEventListener('input', validarNotas);
      i.addEventListener('change', validarNotas);
    });
    validarNotas();
  };
  $('#grupo').onchange = (e) => { state.grupoId = Number(e.target.value); cargar(); };
  $('#guardar').onclick = async () => {
    if (!validarNotas()) return;
    const notas = [...$('#lista').querySelectorAll('input[data-id]')].filter((i) => i.value !== '').map((i) => ({ inscripcion_id: Number(i.dataset.id), nota_final: Number(i.value) }));
    try { await api(`/docente/grupos/${state.grupoId}/notas`, { method: 'PUT', body: { notas } }); toast('Notas guardadas'); cargar(); } catch (e) { toast(e.message); }
  };
  await cargar();
}

async function renderReportes() {
  const filas = await api('/admin/reportes/ocupacion');
  const cols = [
    { key: 'periodo', label: 'Periodo' }, { key: 'materia_codigo', label: 'Materia' },
    { key: 'paralelo', label: 'Paralelo' }, { key: 'docente', label: 'Docente' },
    { key: 'cupo_maximo', label: 'Cupo' }, { key: 'inscritos', label: 'Inscritos' },
    { key: 'cupos_disponibles', label: 'Disponibles' }, { key: 'porcentaje', label: 'Ocupación %' },
  ];
  $('#content').innerHTML = `<h2>Reportes</h2><div class="toolbar"><button id="csv">Exportar CSV</button></div><div id="ocup">${tabla(cols, filas)}</div>`;
  $('#csv').onclick = async () => {
    const res = await fetch('/api/admin/reportes/ocupacion?csv_export=true', { headers: { Authorization: `Bearer ${state.token}` } });
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a'); a.href = url; a.download = 'ocupacion.csv'; a.click(); URL.revokeObjectURL(url);
  };
}

async function renderAuditoria() {
  const filas = await api('/admin/auditoria');
  const cols = [
    { key: 'creado_en', label: 'Fecha', render: (v) => String(v).replace('T', ' ').slice(0, 19) },
    { key: 'email', label: 'Usuario' }, { key: 'accion', label: 'Acción' },
    { key: 'tabla', label: 'Tabla' }, { key: 'registro_id', label: 'Registro' },
    { key: 'detalles', label: 'Detalles', render: (v) => JSON.stringify(v) },
  ];
  $('#content').innerHTML = '<h2>Auditoría</h2>' + tabla(cols, filas);
}

function navegar() {
  document.querySelectorAll('#menu button').forEach((b) => b.classList.toggle('active', b.dataset.sec === state.section));
  render().catch((e) => toast(e.message));
}

function renderApp() {
  $('#login-view').classList.add('hidden');
  $('#app-view').classList.remove('hidden');
  $('#user-name').textContent = state.user.nombre;
  $('#user-role').textContent = state.user.rol;
  const menu = MENUS[state.user.rol] || [];
  $('#menu').innerHTML = menu.map(([sec, label]) => `<button data-sec="${sec}">${esc(label)}</button>`).join('');
  $('#menu').querySelectorAll('button').forEach((b) => b.onclick = () => { state.section = b.dataset.sec; navegar(); });
  state.section = menu[0][0];
  navegar();
}

async function init() {
  const btnLogin = $('#login-form button[type="submit"]');
  const validarLogin = () => {
    const email = $('#login-email').value.trim();
    const password = $('#login-password').value;
    let error = '';
    if (!email) error = 'Ingresa tu correo institucional';
    else if (!RE_EMAIL.test(email)) error = 'Correo electrónico inválido';
    else if (!password) error = 'Ingresa tu contraseña';
    $('#login-error').textContent = error;
    btnLogin.disabled = Boolean(error);
    return !error;
  };
  $('#login-email').addEventListener('input', validarLogin);
  $('#login-password').addEventListener('input', validarLogin);
  validarLogin();

  $('#login-form').onsubmit = async (e) => {
    e.preventDefault();
    if (!validarLogin()) return;
    $('#login-error').textContent = '';
    try {
      const datos = await api('/auth/login', { method: 'POST', body: { email: $('#login-email').value, password: $('#login-password').value } });
      state.token = datos.access_token;
      state.user = { nombre: datos.nombre, rol: datos.rol };
      localStorage.setItem('siu_token', state.token);
      localStorage.setItem('siu_user', JSON.stringify(state.user));
      renderApp();
    } catch (err) { errorEn($('#login-error'), err); }
  };
  $('#logout').onclick = () => {
    state.token = null; state.user = null;
    localStorage.removeItem('siu_token'); localStorage.removeItem('siu_user');
    $('#app-view').classList.add('hidden'); $('#login-view').classList.remove('hidden');
  };
  $('#modal-cancel').onclick = cerrarModal;
  $('#modal-save').onclick = () => state.modalSubmit?.();
  $('#btn-password').onclick = async () => abrirFormulario('Cambiar contraseña', [
    { name: 'actual', label: 'Contraseña actual', type: 'password', minLength: 1 },
    { name: 'nueva', label: 'Nueva contraseña (mín. 8)', type: 'password', minLength: 8, validar: (v, form) => v === form.elements.actual.value ? 'Debe ser diferente a la actual' : '' },
  ], null, async (d) => { await api('/auth/cambiar-password', { method: 'POST', body: d }); toast('Contraseña actualizada'); });
  if (state.token && state.user) {
    try { await api('/auth/me'); renderApp(); }
    catch { state.token = null; state.user = null; localStorage.clear(); }
  }
}

init();

