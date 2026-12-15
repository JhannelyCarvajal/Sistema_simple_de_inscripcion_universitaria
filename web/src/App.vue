<script setup>
import { reactive, computed, watch, onMounted } from 'vue'

const MENUS = {
  administrador: [
    ['dashboard', 'Dashboard'], ['facultades', 'Facultades'], ['carreras', 'Carreras'],
    ['materias', 'Materias'], ['plan', 'Plan de estudios'], ['periodos', 'Periodos'],
    ['aulas', 'Aulas'], ['grupos', 'Grupos y horarios'], ['estudiantes', 'Estudiantes'],
    ['docentes', 'Docentes'], ['reportes', 'Reportes'], ['auditoria', 'Auditoría'],
  ],
  estudiante: [
    ['inicio', 'Inicio'], ['oferta', 'Oferta de materias'], ['horario', 'Mi horario'],
    ['inscripciones', 'Mis inscripciones'], ['historial', 'Historial académico'],
  ],
  docente: [
    ['grupos-docente', 'Mis grupos'], ['inscritos-docente', 'Inscritos y notas'],
    ['horario-docente', 'Mi horario'],
  ],
}

const RE_EMAIL = /^[^\s@]+@[^\s@]+\.[^\s@]+$/
const SOLO_LETRAS = /^[A-Za-zÁÉÍÓÚáéíóúÑñÜü '-]+$/
const SOLO_LETRAS_BAD = /[^A-Za-zÁÉÍÓÚáéíóúÑñÜü '-]/g
const SOLO_CODIGO = /^[A-Za-z0-9_-]+$/
const SOLO_CODIGO_BAD = /[^A-Za-z0-9_-]/g
const SOLO_DIGITOS = /^\d+$/
const SOLO_DIGITOS_BAD = /\D/g
const MSG_LETRAS = 'Solo letras, espacios, guiones y apóstrofos'
const MSG_CODIGO = 'Solo letras, números, guiones y guiones bajos'
const MSG_DIGITOS = 'Solo números'

const opciones = (ruta, etiqueta) => () => api(ruta).then((x) => x.map((f) => ({ value: f.id, label: etiqueta(f) })))

const CAMPOS = {
  facultades: [{ name: 'nombre', label: 'Nombre', minLength: 2, patron: SOLO_LETRAS, sanitizar: SOLO_LETRAS_BAD, mensajePatron: MSG_LETRAS }],
  carreras: [
    { name: 'facultad_id', label: 'Facultad', type: 'select', options: opciones('/facultades', (f) => f.nombre) },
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
    { name: 'fecha_fin', label: 'Fin del periodo', type: 'date', validar: (_, f) => validarFechas(f) },
    { name: 'inscripcion_inicio', label: 'Inicio de inscripciones', type: 'date' },
    { name: 'inscripcion_fin', label: 'Fin de inscripciones', type: 'date', validar: (_, f) => validarFechas(f) },
  ],
  estudiantes: [
    { name: 'codigo', label: 'Código', minLength: 2, patron: SOLO_CODIGO, sanitizar: SOLO_CODIGO_BAD, mensajePatron: MSG_CODIGO },
    { name: 'cedula', label: 'Cédula', minLength: 2, patron: SOLO_DIGITOS, sanitizar: SOLO_DIGITOS_BAD, mensajePatron: MSG_DIGITOS },
    { name: 'nombres', label: 'Nombres', minLength: 2, patron: SOLO_LETRAS, sanitizar: SOLO_LETRAS_BAD, mensajePatron: MSG_LETRAS },
    { name: 'apellidos', label: 'Apellidos', minLength: 2, patron: SOLO_LETRAS, sanitizar: SOLO_LETRAS_BAD, mensajePatron: MSG_LETRAS },
    { name: 'email', label: 'Correo', type: 'email', soloCrear: true },
    { name: 'password', label: 'Contraseña temporal (opcional)', type: 'password', soloCrear: true, required: false, minLength: 8 },
    { name: 'carrera_id', label: 'Carrera', type: 'select', options: opciones('/carreras', (f) => f.nombre) },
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
    { name: 'materia_id', label: 'Materia', type: 'select', options: opciones('/materias', (f) => `${f.codigo} - ${f.nombre}`) },
    { name: 'periodo_id', label: 'Periodo', type: 'select', options: opciones('/periodos', (f) => f.nombre) },
    { name: 'docente_id', label: 'Docente', type: 'select', required: false, options: () => api('/docentes').then((x) => [{ value: '', label: 'Sin docente' }, ...x.map((f) => ({ value: f.id, label: `${f.nombres} ${f.apellidos}` }))]) },
    {
      name: 'aula_id', label: 'Aula', type: 'select', required: false,
      options: () => api('/aulas').then((x) => [{ value: '', label: 'Sin aula' }, ...x.map((f) => ({ value: f.id, label: `${f.nombre} (${f.capacidad})`, capacidad: f.capacidad }))]),
    },
    { name: 'paralelo', label: 'Paralelo', minLength: 1, maxLength: 5, patron: SOLO_CODIGO, sanitizar: SOLO_CODIGO_BAD, mensajePatron: MSG_CODIGO },
    { name: 'cupo_maximo', label: 'Cupo máximo', type: 'number', min: 1, integer: true, validar: validarCupo },
  ],
}

const COLUMNAS = {
  facultades: [{ key: 'id', label: 'ID' }, { key: 'nombre', label: 'Nombre' }],
  carreras: [{ key: 'nombre', label: 'Carrera' }, { key: 'facultad', label: 'Facultad' }, { key: 'duracion_semestres', label: 'Semestres' }],
  materias: [{ key: 'codigo', label: 'Código' }, { key: 'nombre', label: 'Materia' }, { key: 'creditos', label: 'Créditos' }],
  aulas: [{ key: 'nombre', label: 'Aula' }, { key: 'capacidad', label: 'Capacidad' }],
  periodos: [{ key: 'nombre', label: 'Periodo' }, { key: 'fecha_inicio', label: 'Inicio' }, { key: 'fecha_fin', label: 'Fin' }, { key: 'activo', label: 'Activo', bool: true }],
  estudiantes: [{ key: 'codigo', label: 'Código' }, { key: 'cedula', label: 'Cédula' }, { key: 'nombres', label: 'Nombres' }, { key: 'apellidos', label: 'Apellidos' }, { key: 'carrera', label: 'Carrera' }, { key: 'estado', label: 'Estado' }],
  docentes: [{ key: 'cedula', label: 'Cédula' }, { key: 'nombres', label: 'Nombres' }, { key: 'apellidos', label: 'Apellidos' }, { key: 'especialidad', label: 'Especialidad' }, { key: 'email', label: 'Correo' }],
}

const DIAS = ['', 'Lunes', 'Martes', 'Miércoles', 'Jueves', 'Viernes', 'Sábado', 'Domingo']
const HORAS = ['07:00', '08:00', '09:00', '10:00', '11:00', '12:00', '13:00', '14:00', '15:00', '16:00', '17:00', '18:00', '19:00', '20:00', '21:00']

const state = reactive({
  token: localStorage.getItem('siu_token') || '',
  user: JSON.parse(localStorage.getItem('siu_user') || 'null'),
  section: '',
  datos: [],
  extra: [],
  carreras: [],
  materias: [],
  aulas: [],
  periodos: [],
  docentes: [],
  estudiantes: [],
  cargando: false,
  q: '',
  periodoSeleccionado: '',
  semestre: '',
  textoOferta: '',
  carreraId: null,
  materiaId: null,
  grupoId: null,
  resumen: null,
  historial: null,
  dashboard: null,
  plan: [],
  notas: {},
  formCampos: [],
  form: {},
  formTitulo: '',
  modal: false,
  guardarFormulario: null,
  loginEmail: '',
  loginPassword: '',
  loginError: '',
  liveError: '',
  toast: '',
})

const menu = computed(() => MENUS[state.user?.rol] || [])
const esCrud = computed(() => Boolean(COLUMNAS[state.section]))
const tituloSeccion = computed(() => menu.value.find((m) => m[0] === state.section)?.[1] || state.section)
const columnas = computed(() => COLUMNAS[state.section] || [])
const loginValido = computed(() => RE_EMAIL.test(state.loginEmail.trim()) && state.loginPassword.length > 0)
const notasValidas = computed(() => {
  const valores = Object.values(state.notas).filter((v) => v !== '' && v !== null && v !== undefined)
  return valores.length > 0 && valores.every((v) => !Number.isNaN(Number(v)) && Number(v) >= 0 && Number(v) <= 100)
})

let temporizadorBusqueda = null

function avisar(mensaje) {
  state.toast = mensaje
  setTimeout(() => { if (state.toast === mensaje) state.toast = '' }, 3500)
}

async function api(ruta, opciones = {}) {
  const cabeceras = { ...(opciones.headers || {}) }
  if (opciones.body) cabeceras['Content-Type'] = 'application/json'
  if (state.token) cabeceras.Authorization = `Bearer ${state.token}`
  const respuesta = await fetch('/api' + ruta, {
    ...opciones,
    headers: cabeceras,
    body: opciones.body ? JSON.stringify(opciones.body) : undefined,
  })
  let datos
  try { datos = await respuesta.json() } catch { datos = { detail: await respuesta.text() } }
  if (!respuesta.ok) {
    state.liveError = datos.detail || `Error ${respuesta.status}`
    throw new Error(state.liveError)
  }
  state.liveError = ''
  return datos
}

function validarFechas(form) {
  if (form.fecha_inicio && form.fecha_fin && form.fecha_fin <= form.fecha_inicio) return 'La fecha de fin debe ser posterior al inicio'
  if (form.inscripcion_inicio && form.inscripcion_fin && form.inscripcion_fin < form.inscripcion_inicio) return 'El fin de inscripciones no puede ser menor al inicio'
  return ''
}

function validarHora(form) {
  if (form.hora_inicio && form.hora_fin && form.hora_fin <= form.hora_inicio) return 'La hora de fin debe ser posterior a la de inicio'
  return ''
}

function validarCupo(valor, form, _) {
  const capacidad = form._capacidadAula
  if (capacidad && Number(valor) > Number(capacidad)) return `El cupo no puede superar la capacidad del aula (${capacidad})`
  return ''
}

function validarNacimiento(valor) {
  const ayer = new Date()
  ayer.setDate(ayer.getDate() - 1)
  if (valor >= ayer.toISOString().slice(0, 10)) return 'La fecha de nacimiento debe ser anterior a hoy'
  return ''
}

function errorCampo(campo) {
  const valor = state.form[campo.name]
  if (campo.required !== false && (valor === '' || valor === null || valor === undefined)) return 'Este campo es obligatorio'
  if (valor === '' || valor === null || valor === undefined) return ''
  if (campo.type === 'email' && !RE_EMAIL.test(valor)) return 'Correo electrónico inválido'
  if (campo.type === 'number') {
    const n = Number(valor)
    if (Number.isNaN(n)) return 'Debe ser un número'
    if (campo.integer && !Number.isInteger(n)) return 'Debe ser un entero'
    if (campo.min !== undefined && n < campo.min) return `El mínimo es ${campo.min}`
    if (campo.max !== undefined && n > campo.max) return `El máximo es ${campo.max}`
  }
  if (campo.patron && !campo.patron.test(String(valor))) return campo.mensajePatron || 'Formato inválido'
  if (campo.minLength && String(valor).length < campo.minLength) return `Mínimo ${campo.minLength} caracteres`
  if (campo.maxLength && String(valor).length > campo.maxLength) return `Máximo ${campo.maxLength} caracteres`
  if (campo.validar) return campo.validar(valor, state.form, campo) || ''
  return ''
}

const erroresFormulario = computed(() => {
  const errores = {}
  for (const campo of state.formCampos) errores[campo.name] = errorCampo(campo)
  return errores
})

const formularioValido = computed(() => Object.values(erroresFormulario.value).every((error) => !error))

function validarFormulario() {
  return formularioValido.value
}

function alEscribir(campo, evento) {
  if (campo.sanitizar) evento.target.value = evento.target.value.replace(campo.sanitizar, '')
  state.form[campo.name] = evento.target.value
  if (campo.name === 'aula_id') {
    state.form._capacidadAula = evento.target.selectedOptions[0]?.dataset.capacidad || ''
  }
}

async function abrirFormulario(titulo, campos, valores, guardar) {
  state.formTitulo = titulo
  state.formCampos = campos
  state.form = {}
  state.liveError = ''
  for (const campo of campos) {
    if (valores && campo.soloCrear) continue
    state.form[campo.name] = valores?.[campo.name] ?? (campo.type === 'select' ? '' : '')
  }
  for (const campo of campos) {
    if (campo.type !== 'select' || !campo.options) continue
    campo.opcionesCargadas = await campo.options()
  }
  if (state.form.aula_id) {
    const aula = (campos.find((c) => c.name === 'aula_id')?.opcionesCargadas || []).find((o) => String(o.value) === String(state.form.aula_id))
    state.form._capacidadAula = aula?.capacidad || ''
  }
  state.guardarFormulario = guardar
  state.modal = true
}

async function guardar() {
  if (!validarFormulario()) return
  const datos = {}
  for (const campo of state.formCampos) {
    if (state.form[campo.name] === null || state.form[campo.name] === undefined) continue
    let valor = state.form[campo.name]
    if (valor === '' && campo.required === false) valor = null
    else if (campo.type === 'number' || (campo.type === 'select' && /_id$/.test(campo.name))) valor = valor === '' ? null : Number(valor)
    datos[campo.name] = valor
  }
  await state.guardarFormulario(datos)
  state.modal = false
}

async function login() {
  if (!loginValido.value) return
  try {
    const datos = await api('/auth/login', { method: 'POST', body: { email: state.loginEmail, password: state.loginPassword } })
    state.token = datos.access_token
    state.user = { nombre: datos.nombre, rol: datos.rol }
    localStorage.setItem('siu_token', state.token)
    localStorage.setItem('siu_user', JSON.stringify(state.user))
    state.loginError = ''
    ir(menu.value[0][0])
  } catch (error) {
    state.loginError = error.message
  }
}

function logout() {
  state.token = ''
  state.user = null
  localStorage.removeItem('siu_token')
  localStorage.removeItem('siu_user')
}

function ir(seccion) {
  state.section = seccion
  state.q = ''
  state.datos = []
  state.extra = []
  cargar()
}

async function cargar() {
  state.cargando = true
  try {
    switch (state.section) {
      case 'dashboard': state.dashboard = await api('/admin/dashboard'); break
      case 'inicio': await cargarInicio(); break
      case 'oferta': await cargarOferta(); break
      case 'horario':
      case 'horario-docente':
        state.datos = await api(state.section === 'horario' ? '/estudiante/horario' : '/docente/horario')
        break
      case 'inscripciones': state.datos = await api('/estudiante/inscripciones'); break
      case 'historial': state.historial = await api('/estudiante/historial'); break
      case 'grupos-docente': state.datos = await api('/docente/grupos'); break
      case 'inscritos-docente': await cargarInscritosDocente(); break
      case 'plan': await cargarPlan(); break
      case 'prerrequisitos': await cargarPrerrequisitos(); break
      case 'grupos': await cargarGrupos(); break
      case 'horarios-grupo': await cargarHorarios(); break
      case 'inscritos-grupo': await cargarInscritosGrupo(); break
      case 'reportes': state.datos = await api('/admin/reportes/ocupacion'); break
      case 'auditoria': state.datos = await api('/admin/auditoria'); break
      default:
        if (esCrud.value) state.datos = await api(`/${state.section}?q=${encodeURIComponent(state.q)}`)
    }
  } catch (error) {
    avisar(error.message)
  } finally {
    state.cargando = false
  }
}

watch(() => state.q, () => {
  clearTimeout(temporizadorBusqueda)
  temporizadorBusqueda = setTimeout(cargar, 300)
})

async function cargarInicio() {
  state.resumen = await api('/estudiante/resumen')
}

async function cargarOferta() {
  const params = new URLSearchParams()
  if (state.semestre) params.set('semestre', state.semestre)
  if (state.textoOferta) params.set('q', state.textoOferta)
  state.datos = await api('/estudiante/oferta' + (params.toString() ? '?' + params : ''))
}

async function inscribirse(grupoId) {
  try {
    await api('/estudiante/inscripciones', { method: 'POST', body: { grupo_id: grupoId } })
    avisar('Inscripción registrada')
    cargarOferta()
  } catch (error) { avisar(error.message) }
}

async function retirarse(id) {
  if (!window.confirm('¿Retirarte de esta materia?')) return
  try {
    await api(`/estudiante/inscripciones/${id}/retirar`, { method: 'PATCH' })
    avisar('Retiro registrado')
    cargar()
  } catch (error) { avisar(error.message) }
}

async function cargarPlan() {
  state.carreras = await api('/carreras')
  if (!state.carreraId && state.carreras.length) state.carreraId = state.carreras[0].id
  state.plan = await api(`/carreras/${state.carreraId}/plan`)
}

async function cargarPrerrequisitos() {
  state.materias = await api('/materias')
  if (!state.materiaId && state.materias.length) state.materiaId = state.materias[0].id
  state.datos = await api(`/materias/${state.materiaId}/prerrequisitos`)
}

async function cargarGrupos() {
  state.periodos = await api('/periodos')
  if (!state.periodoSeleccionado) state.periodoSeleccionado = state.periodos.find((p) => p.activo)?.id || ''
  const params = new URLSearchParams({ q: state.q })
  if (state.periodoSeleccionado) params.set('periodo_id', state.periodoSeleccionado)
  state.datos = await api('/grupos?' + params)
}

async function cargarHorarios() {
  state.datos = await api(`/grupos/${state.grupoId}/horarios`)
}

async function cargarInscritosGrupo() {
  state.datos = await api(`/admin/grupos/${state.grupoId}/inscritos`)
}

async function cargarInscritosDocente() {
  state.datos = await api('/docente/grupos')
  if (!state.grupoId && state.datos.length) state.grupoId = state.datos[0].id
  const filas = await api(`/docente/grupos/${state.grupoId}/inscritos`)
  state.extra = filas
  state.notas = {}
  for (const fila of filas) state.notas[fila.inscripcion_id] = fila.nota_final ?? ''
}

async function guardarNotas() {
  if (!notasValidas.value) return
  const notas = Object.entries(state.notas)
    .filter(([, valor]) => valor !== '' && valor !== null)
    .map(([id, valor]) => ({ inscripcion_id: Number(id), nota_final: Number(valor) }))
  try {
    await api(`/docente/grupos/${state.grupoId}/notas`, { method: 'PUT', body: { notas } })
    avisar('Notas guardadas')
    cargarInscritosDocente()
  } catch (error) { avisar(error.message) }
}

function bloqueEn(dia, hora) {
  return state.datos.find((b) => Number(b.dia_semana) === dia && b.hora_inicio.slice(0, 2) <= hora && b.hora_fin.slice(0, 2) > hora)
}

async function accionesCrud(fila, accion) {
  const id = fila?.id
  if (accion === 'editar') {
    await abrirFormulario(`Editar ${state.section}`, CAMPOS[state.section], fila, async (datos) => {
      await api(`/${state.section}/${id}`, { method: 'PUT', body: datos })
      avisar('Guardado')
      cargar()
    })
  } else if (accion === 'borrar') {
    if (!window.confirm('¿Eliminar este registro?')) return
    try { await api(`/${state.section}/${id}`, { method: 'DELETE' }); avisar('Eliminado'); cargar() }
    catch (error) { avisar(error.message) }
  } else if (accion === 'nuevo') {
    await abrirFormulario(`Nuevo ${state.section}`, CAMPOS[state.section], null, async (datos) => {
      await api(`/${state.section}`, { method: 'POST', body: datos })
      avisar('Creado')
      cargar()
    })
  } else if (accion === 'activar') {
    try { await api(`/periodos/${id}/activar`, { method: 'POST' }); avisar('Periodo activado'); cargar() }
    catch (error) { avisar(error.message) }
  } else if (accion === 'prereq') {
    state.materiaId = id
    ir('prerrequisitos')
  } else if (accion === 'reset') {
    await abrirFormulario('Restablecer contraseña', [{ name: 'nueva', label: 'Nueva contraseña (mín. 8)', type: 'password', minLength: 8 }], null, async (datos) => {
      await api(`/usuarios/${fila.usuario_id}/reset-password`, { method: 'POST', body: datos })
      avisar('Contraseña restablecida')
    })
  } else if (accion === 'estado') {
    await abrirFormulario('Cambiar estado', [{ name: 'estado', label: 'Estado', type: 'select', options: async () => ['activo', 'inactivo', 'egresado'].map((v) => ({ value: v, label: v })) }], null, async (datos) => {
      await api(`/estudiantes/${id}/estado`, { method: 'PATCH', body: datos })
      avisar('Estado actualizado')
      cargar()
    })
  }
}

async function buscarOferta() {
  clearTimeout(temporizadorBusqueda)
  temporizadorBusqueda = setTimeout(cargarOferta, 300)
}

async function exportarCsv() {
  const respuesta = await fetch('/api/admin/reportes/ocupacion?csv_export=true', { headers: { Authorization: `Bearer ${state.token}` } })
  const blob = await respuesta.blob()
  const enlace = document.createElement('a')
  enlace.href = URL.createObjectURL(blob)
  enlace.download = 'ocupacion.csv'
  enlace.click()
  URL.revokeObjectURL(enlace.href)
}

onMounted(async () => {
  if (state.token) {
    try { await api('/auth/me'); ir(menu.value[0][0]) }
    catch { logout() }
  }
})
</script>

<template>
  <div v-if="!state.user" class="login-view">
    <form class="card login-card" @submit.prevent="login">
      <h1>Inscripción Universitaria</h1>
      <p class="muted">Ingresa con tu cuenta institucional</p>
      <label>Correo electrónico<input v-model="state.loginEmail" type="email" autocomplete="username" /></label>
      <label>Contraseña<input v-model="state.loginPassword" type="password" autocomplete="current-password" /></label>
      <button class="primary" type="submit" :disabled="!loginValido">Iniciar sesión</button>
      <div class="error">{{ state.loginError }}</div>
    </form>
  </div>

  <div v-else class="app">
    <aside class="sidebar">
      <div class="brand">Universidad<span>Inscripciones</span></div>
      <nav>
        <button v-for="item in menu" :key="item[0]" :class="{ active: state.section === item[0] }" @click="ir(item[0])">{{ item[1] }}</button>
      </nav>
      <button class="ghost" @click="logout">Cerrar sesión</button>
    </aside>
    <div class="main">
      <header class="topbar">
        <div><strong>{{ state.user.nombre }}</strong> <span class="badge">{{ state.user.rol }}</span></div>
        <button class="ghost" @click="abrirFormulario('Cambiar contraseña', [
          { name: 'actual', label: 'Contraseña actual', type: 'password' },
          { name: 'nueva', label: 'Nueva contraseña (mín. 8)', type: 'password', minLength: 8, validar: (v, f) => v === f.actual ? 'Debe ser diferente a la actual' : '' },
        ], null, async (datos) => { await api('/auth/cambiar-password', { method: 'POST', body: datos }); avisar('Contraseña actualizada') })">Cambiar contraseña</button>
      </header>
      <div v-if="state.liveError" class="live-error visible" role="alert">{{ state.liveError }}</div>

      <main id="content">
        <h2>{{ tituloSeccion }}</h2>
        <p v-if="state.cargando" class="muted">Cargando...</p>

        <template v-if="state.section === 'dashboard'">
          <div class="grid stats">
            <div class="stat"><div class="num">{{ state.dashboard?.estudiantes_activos ?? '—' }}</div><div class="lbl">Estudiantes activos</div></div>
            <div class="stat"><div class="num">{{ state.dashboard?.docentes ?? '—' }}</div><div class="lbl">Docentes</div></div>
            <div class="stat"><div class="num">{{ state.dashboard?.grupos_periodo_activo ?? '—' }}</div><div class="lbl">Grupos del periodo</div></div>
            <div class="stat"><div class="num">{{ state.dashboard?.inscripciones_activas ?? '—' }}</div><div class="lbl">Inscripciones activas</div></div>
            <div class="stat"><div class="num">{{ state.dashboard?.grupos_llenos ?? '—' }}</div><div class="lbl">Grupos llenos</div></div>
          </div>
        </template>

        <template v-else-if="esCrud">
          <div class="toolbar">
            <input v-model="state.q" placeholder="Buscar por nombre, código o cédula..." />
            <button class="primary" @click="accionesCrud(null, 'nuevo')">Nuevo</button>
          </div>
          <p class="muted">{{ state.datos.length }} registro(s)</p>
          <div class="table-wrap">
            <table>
              <thead><tr><th v-for="col in columnas" :key="col.key">{{ col.label }}</th><th>Acciones</th></tr></thead>
              <tbody>
                <tr v-for="fila in state.datos" :key="fila.id">
                  <td v-for="col in columnas" :key="col.key">{{ col.bool ? (fila[col.key] ? 'Sí' : 'No') : fila[col.key] }}</td>
                  <td>
                    <div class="row-actions">
                      <button @click="accionesCrud(fila, 'editar')">Editar</button>
                      <button class="danger" @click="accionesCrud(fila, 'borrar')">Eliminar</button>
                      <button v-if="state.section === 'periodos'" :disabled="fila.activo" @click="accionesCrud(fila, 'activar')">Activar</button>
                      <button v-if="state.section === 'materias'" @click="accionesCrud(fila, 'prereq')">Prerrequisitos</button>
                      <button v-if="state.section === 'estudiantes' || state.section === 'docentes'" @click="accionesCrud(fila, 'reset')">Reset contraseña</button>
                      <button v-if="state.section === 'estudiantes'" @click="accionesCrud(fila, 'estado')">Cambiar estado</button>
                    </div>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
        </template>

        <template v-else-if="state.section === 'plan'">
          <div class="toolbar">
            <select v-model.number="state.carreraId" @change="cargarPlan">
              <option v-for="c in state.carreras" :key="c.id" :value="c.id">{{ c.nombre }}</option>
            </select>
            <button class="primary" @click="abrirFormulario('Agregar materia al plan', [
              { name: 'materia_id', label: 'Materia', type: 'select', options: () => api('/materias').then((x) => x.map((m) => ({ value: m.id, label: m.codigo + ' - ' + m.nombre }))) },
              { name: 'semestre', label: 'Semestre', type: 'number', min: 1, max: 12, integer: true },
            ], null, async (datos) => { await api(`/carreras/${state.carreraId}/plan`, { method: 'POST', body: datos }); avisar('Agregada'); cargarPlan() })">Agregar materia</button>
          </div>
          <div v-for="grupo in state.plan" :key="grupo.semestre" class="card" style="margin-bottom:12px">
            <h3>Semestre {{ grupo.semestre }}</h3>
            <div class="table-wrap"><table><thead><tr><th>Código</th><th>Materia</th><th>Créditos</th><th></th></tr></thead>
              <tbody><tr v-for="m in grupo.materias" :key="m.id"><td>{{ m.codigo }}</td><td>{{ m.nombre }}</td><td>{{ m.creditos }}</td>
                <td><button class="danger" @click="api(`/carreras/${state.carreraId}/plan/${m.id}`, { method: 'DELETE' }).then(cargarPlan).catch((e) => avisar(e.message))">Quitar</button></td></tr></tbody>
            </table></div>
          </div>
        </template>

        <template v-else-if="state.section === 'prerrequisitos'">
          <p class="muted">Materia: {{ state.materias.find((m) => m.id === state.materiaId)?.codigo }}</p>
          <div class="toolbar">
            <select v-model.number="state.materiaId" @change="cargarPrerrequisitos">
              <option v-for="m in state.materias" :key="m.id" :value="m.id">{{ m.codigo }} - {{ m.nombre }}</option>
            </select>
            <button class="primary" @click="abrirFormulario('Agregar prerrequisito', [
              { name: 'prerrequisito_id', label: 'Materia prerrequisito', type: 'select', options: () => api('/materias').then((x) => x.map((m) => ({ value: m.id, label: m.codigo + ' - ' + m.nombre }))) },
            ], null, async (datos) => { await api(`/materias/${state.materiaId}/prerrequisitos`, { method: 'POST', body: datos }); avisar('Agregado'); cargarPrerrequisitos() })">Agregar</button>
          </div>
          <div class="table-wrap"><table><thead><tr><th>Código</th><th>Materia</th><th>Créditos</th><th></th></tr></thead>
            <tbody><tr v-for="m in state.datos" :key="m.id"><td>{{ m.codigo }}</td><td>{{ m.nombre }}</td><td>{{ m.creditos }}</td>
              <td><button class="danger" @click="api(`/materias/${state.materiaId}/prerrequisitos/${m.id}`, { method: 'DELETE' }).then(cargarPrerrequisitos).catch((e) => avisar(e.message))">Quitar</button></td></tr></tbody>
          </table></div>
        </template>

        <template v-else-if="state.section === 'grupos'">
          <div class="toolbar">
            <input v-model="state.q" placeholder="Buscar materia, docente o aula..." />
            <select v-model.number="state.periodoSeleccionado" @change="cargarGrupos">
              <option value="">Todos los periodos</option>
              <option v-for="p in state.periodos" :key="p.id" :value="p.id">{{ p.nombre }}</option>
            </select>
            <button class="primary" @click="abrirFormulario('Nuevo grupo', CAMPOS.grupos, null, async (datos) => { await api('/grupos', { method: 'POST', body: datos }); avisar('Creado'); cargarGrupos() })">Nuevo grupo</button>
          </div>
          <div class="table-wrap"><table><thead><tr><th>Materia</th><th>Paralelo</th><th>Periodo</th><th>Docente</th><th>Aula</th><th>Inscritos</th><th>Disponibles</th><th>Acciones</th></tr></thead>
            <tbody><tr v-for="g in state.datos" :key="g.id">
              <td>{{ g.materia_codigo }} - {{ g.materia }}</td><td>{{ g.paralelo }}</td><td>{{ g.periodo }}</td>
              <td>{{ g.docente }}</td><td>{{ g.aula }}</td><td>{{ g.inscritos }}</td><td>{{ g.cupos_disponibles }}</td>
              <td><div class="row-actions">
                <button @click="state.grupoId = g.id; ir('horarios-grupo')">Horarios</button>
                <button @click="state.grupoId = g.id; ir('inscritos-grupo')">Inscritos</button>
                <button @click="abrirFormulario('Editar grupo', CAMPOS.grupos, g, async (datos) => { await api(`/grupos/${g.id}`, { method: 'PUT', body: datos }); avisar('Guardado'); cargarGrupos() })">Editar</button>
                <button class="danger" @click="api(`/grupos/${g.id}`, { method: 'DELETE' }).then(cargarGrupos).catch((e) => avisar(e.message))">Eliminar</button>
              </div></td>
            </tr></tbody>
          </table></div>
        </template>

        <template v-else-if="state.section === 'horarios-grupo'">
          <div class="toolbar"><button class="primary" @click="abrirFormulario('Nuevo bloque', [
            { name: 'dia_semana', label: 'Día (1=Lunes, 7=Domingo)', type: 'number', min: 1, max: 7, integer: true },
            { name: 'hora_inicio', label: 'Hora inicio', type: 'time' },
            { name: 'hora_fin', label: 'Hora fin', type: 'time', validar: (_, f) => validarHora(f) },
          ], null, async (datos) => { await api(`/grupos/${state.grupoId}/horarios`, { method: 'POST', body: datos }); avisar('Agregado'); cargarHorarios() })">Agregar bloque</button></div>
          <div class="table-wrap"><table><thead><tr><th>Día</th><th>Desde</th><th>Hasta</th><th></th></tr></thead>
            <tbody><tr v-for="h in state.datos" :key="h.id"><td>{{ DIAS[h.dia_semana] }}</td><td>{{ h.hora_inicio }}</td><td>{{ h.hora_fin }}</td>
              <td><button class="danger" @click="api(`/grupos/${state.grupoId}/horarios/${h.id}`, { method: 'DELETE' }).then(cargarHorarios).catch((e) => avisar(e.message))">Quitar</button></td></tr></tbody>
          </table></div>
        </template>

        <template v-else-if="state.section === 'inscritos-grupo'">
          <div class="toolbar"><button class="primary" @click="abrirFormulario('Inscribir manualmente', [
            { name: 'estudiante_id', label: 'Estudiante', type: 'select', options: () => api('/estudiantes').then((x) => x.map((e) => ({ value: e.id, label: e.codigo + ' - ' + e.nombres + ' ' + e.apellidos }))) },
          ], null, async (datos) => { await api('/admin/inscripciones', { method: 'POST', body: { estudiante_id: datos.estudiante_id, grupo_id: state.grupoId } }); avisar('Inscrito'); cargarInscritosGrupo() })">Inscribir estudiante</button></div>
          <div class="table-wrap"><table><thead><tr><th>Código</th><th>Estudiante</th><th>Estado</th><th>Nota</th><th></th></tr></thead>
            <tbody><tr v-for="f in state.datos" :key="f.inscripcion_id"><td>{{ f.codigo }}</td><td>{{ f.estudiante }}</td><td>{{ f.estado }}</td><td>{{ f.nota_final }}</td>
              <td><button class="danger" :disabled="!f.puede_retirar" title="No se puede retirar si está calificada o el periodo terminó"
                @click="api(`/admin/inscripciones/${f.inscripcion_id}/retirar`, { method: 'PATCH' }).then(cargarInscritosGrupo).catch((e) => avisar(e.message))">Retirar</button></td></tr></tbody>
          </table></div>
        </template>

        <template v-else-if="state.section === 'reportes'">
          <div class="toolbar"><button @click="exportarCsv">Exportar CSV</button></div>
          <div class="table-wrap"><table><thead><tr><th>Periodo</th><th>Materia</th><th>Paralelo</th><th>Docente</th><th>Cupo</th><th>Inscritos</th><th>Disponibles</th><th>Ocupación %</th></tr></thead>
            <tbody><tr v-for="f in state.datos" :key="f.grupo_id"><td>{{ f.periodo }}</td><td>{{ f.materia_codigo }}</td><td>{{ f.paralelo }}</td><td>{{ f.docente }}</td><td>{{ f.cupo_maximo }}</td><td>{{ f.inscritos }}</td><td>{{ f.cupos_disponibles }}</td><td>{{ f.porcentaje }}</td></tr></tbody>
          </table></div>
        </template>

        <template v-else-if="state.section === 'auditoria'">
          <div class="table-wrap"><table><thead><tr><th>Fecha</th><th>Usuario</th><th>Acción</th><th>Tabla</th><th>Registro</th><th>Detalles</th></tr></thead>
            <tbody><tr v-for="a in state.datos" :key="a.id"><td>{{ String(a.creado_en).replace('T', ' ').slice(0, 19) }}</td><td>{{ a.email }}</td><td>{{ a.accion }}</td><td>{{ a.tabla }}</td><td>{{ a.registro_id }}</td><td>{{ JSON.stringify(a.detalles) }}</td></tr></tbody>
          </table></div>
        </template>

        <template v-else-if="state.section === 'inicio'">
          <div class="grid stats">
            <div class="stat"><div class="num">{{ state.resumen?.periodo?.nombre || '—' }}</div><div class="lbl">Periodo activo</div></div>
            <div class="stat"><div class="num">{{ state.resumen?.creditos_inscritos ?? '—' }}/{{ state.resumen?.max_creditos ?? '—' }}</div><div class="lbl">Créditos inscritos</div></div>
            <div class="stat"><div class="num">{{ state.resumen?.materias_inscritas ?? '—' }}</div><div class="lbl">Materias inscritas</div></div>
          </div>
          <div class="card" style="margin-top:16px">
            <h3>Inscripciones {{ state.resumen?.inscripciones_abiertas ? 'abiertas' : 'cerradas' }}</h3>
            <p class="muted">Del {{ state.resumen?.fecha_inicio }} al {{ state.resumen?.fecha_fin }}</p>
            <button v-if="state.resumen?.inscripciones_abiertas" class="primary" @click="ir('oferta')">Ver oferta</button>
          </div>
        </template>

        <template v-else-if="state.section === 'oferta'">
          <div class="toolbar">
            <select v-model="state.semestre" @change="cargarOferta">
              <option value="">Todos los semestres</option>
              <option v-for="n in 12" :key="n" :value="n">Semestre {{ n }}</option>
            </select>
            <input v-model="state.textoOferta" placeholder="Buscar materia..." @input="buscarOferta" />
          </div>
          <div class="oferta">
            <div v-for="g in state.datos" :key="g.grupo_id" class="materia">
              <div class="code">{{ g.materia_codigo }} · Sem. {{ g.semestre }} · {{ g.creditos }} créditos</div>
              <h3>{{ g.materia }}</h3>
              <p class="muted">Paralelo {{ g.paralelo }} · {{ g.docente || 'Sin docente' }} · {{ g.aula || 'Sin aula' }}</p>
              <div><span v-for="h in g.horarios" :key="h.id" class="chip">{{ DIAS[h.dia_semana] }} {{ h.hora_inicio }}-{{ h.hora_fin }}</span></div>
              <p><span class="chip" :class="g.cupos_disponibles > 0 ? 'ok' : 'bad'">{{ g.cupos_disponibles }} cupos libres</span>
                <span v-if="g.ya_inscrito" class="chip ok">Ya inscrito</span>
                <span v-if="g.ya_aprobada" class="chip ok">Aprobada</span></p>
              <div><span v-for="r in g.razones" :key="r" class="chip bad">{{ r }}</span></div>
              <button class="primary" :disabled="!g.puede_inscribirse" @click="inscribirse(g.grupo_id)">Inscribirme</button>
            </div>
          </div>
          <p v-if="!state.datos.length" class="muted">No hay grupos ofertados para tu carrera.</p>
        </template>

        <template v-else-if="state.section === 'horario' || state.section === 'horario-docente'">
          <div v-if="state.datos.length" class="horario-scroll"><div class="horario-grid">
            <div v-for="dia in ['Hora','Lunes','Martes','Miércoles','Jueves','Viernes','Sábado','Domingo']" :key="dia" class="head">{{ dia }}</div>
            <template v-for="hora in HORAS" :key="hora">
              <div class="head">{{ hora }}</div>
              <template v-for="dia in 7" :key="dia">
                <div v-if="bloqueEn(dia, hora)" class="bloque">
                  {{ bloqueEn(dia, hora).materia_codigo || bloqueEn(dia, hora).materia }}<br />
                  {{ bloqueEn(dia, hora).paralelo }}<br />
                  {{ bloqueEn(dia, hora).hora_inicio }}-{{ bloqueEn(dia, hora).hora_fin }}
                </div>
                <div v-else></div>
              </template>
            </template>
          </div></div>
          <p v-else class="muted">No tienes bloques de horario.</p>
        </template>

        <template v-else-if="state.section === 'inscripciones'">
          <div class="table-wrap"><table><thead><tr><th>Código</th><th>Materia</th><th>Paralelo</th><th>Docente</th><th>Estado</th><th>Nota</th><th></th></tr></thead>
            <tbody><tr v-for="i in state.datos" :key="i.inscripcion_id"><td>{{ i.materia_codigo }}</td><td>{{ i.materia }}</td><td>{{ i.paralelo }}</td><td>{{ i.docente }}</td><td>{{ i.estado }}</td><td>{{ i.nota_final }}</td>
              <td><button v-if="i.puede_retirar" class="danger" @click="retirarse(i.inscripcion_id)">Retirarme</button></td></tr></tbody>
          </table></div>
        </template>

        <template v-else-if="state.section === 'historial'">
          <div class="grid stats">
            <div class="stat"><div class="num">{{ state.historial?.promedio ?? '—' }}</div><div class="lbl">Promedio</div></div>
            <div class="stat"><div class="num">{{ state.historial?.creditos_aprobados ?? '—' }}</div><div class="lbl">Créditos aprobados</div></div>
            <div class="stat"><div class="num">{{ Math.round((state.historial?.avance || 0) * 100) }}%</div><div class="lbl">Avance del plan</div></div>
          </div>
          <details v-for="p in state.historial?.periodos || []" :key="p.periodo" open>
            <summary>{{ p.periodo }}</summary>
            <div class="table-wrap"><table><thead><tr><th>Código</th><th>Materia</th><th>Créditos</th><th>Estado</th><th>Nota</th></tr></thead>
              <tbody><tr v-for="i in p.inscripciones" :key="i.inscripcion_id"><td>{{ i.materia_codigo }}</td><td>{{ i.materia }}</td><td>{{ i.creditos }}</td><td>{{ i.estado }}</td><td>{{ i.nota_final }}</td></tr></tbody>
            </table></div>
          </details>
        </template>

        <template v-else-if="state.section === 'grupos-docente'">
          <div class="table-wrap"><table><thead><tr><th>Código</th><th>Materia</th><th>Periodo</th><th>Paralelo</th><th>Inscritos</th><th>Disponibles</th><th></th></tr></thead>
            <tbody><tr v-for="g in state.datos" :key="g.id"><td>{{ g.materia_codigo }}</td><td>{{ g.materia }}</td><td>{{ g.periodo }}</td><td>{{ g.paralelo }}</td><td>{{ g.inscritos }}</td><td>{{ g.cupos_disponibles }}</td>
              <td><button @click="state.grupoId = g.id; ir('inscritos-docente')">Ver inscritos</button></td></tr></tbody>
          </table></div>
        </template>

        <template v-else-if="state.section === 'inscritos-docente'">
          <div class="toolbar">
            <select v-model.number="state.grupoId" @change="cargarInscritosDocente">
              <option v-for="g in state.datos" :key="g.id" :value="g.id">{{ g.materia_codigo }} · {{ g.periodo }} · {{ g.paralelo }}</option>
            </select>
            <button class="primary" :disabled="!notasValidas" @click="guardarNotas">Guardar notas</button>
          </div>
          <div class="table-wrap"><table><thead><tr><th>Código</th><th>Estudiante</th><th>Estado</th><th>Nota final</th></tr></thead>
            <tbody><tr v-for="f in state.extra" :key="f.inscripcion_id"><td>{{ f.codigo }}</td><td>{{ f.estudiante }}</td><td>{{ f.estado }}</td>
              <td><input type="number" min="0" max="100" step="0.01" class="nota-input"
                :class="{ invalido: state.notas[f.inscripcion_id] !== '' && (Number(state.notas[f.inscripcion_id]) < 0 || Number(state.notas[f.inscripcion_id]) > 100) }"
                v-model="state.notas[f.inscripcion_id]" />
                <span v-if="state.notas[f.inscripcion_id] !== '' && (Number(state.notas[f.inscripcion_id]) < 0 || Number(state.notas[f.inscripcion_id]) > 100)" class="nota-error">Nota entre 0 y 100</span>
              </td></tr></tbody>
          </table></div>
        </template>
      </main>
    </div>

    <div v-if="state.modal" class="modal">
      <div class="card modal-card">
        <h2>{{ state.formTitulo }}</h2>
        <form @submit.prevent="guardar">
          <div v-for="campo in state.formCampos" :key="campo.name" class="campo">
            <label>{{ campo.label }}
              <select v-if="campo.type === 'select'" :name="campo.name" v-model="state.form[campo.name]" @change="alEscribir(campo, $event)" :class="{ invalido: erroresFormulario[campo.name] }">
                <option value="">Seleccione...</option>
                <option v-for="op in campo.opcionesCargadas || []" :key="op.value" :value="op.value" :data-capacidad="op.capacidad">{{ op.label }}</option>
              </select>
              <input v-else :type="campo.type || 'text'" :name="campo.name" v-model="state.form[campo.name]" @input="alEscribir(campo, $event)" :class="{ invalido: erroresFormulario[campo.name] }" />
            </label>
            <span class="campo-error">{{ erroresFormulario[campo.name] }}</span>
          </div>
        </form>
        <div class="error">{{ state.liveError }}</div>
        <div class="modal-actions">
          <button class="ghost" @click="state.modal = false">Cancelar</button>
          <button class="primary" :disabled="!formularioValido" @click="guardar">Guardar</button>
        </div>
      </div>
    </div>

    <div v-if="state.toast" class="toast">{{ state.toast }}</div>
  </div>
</template>
