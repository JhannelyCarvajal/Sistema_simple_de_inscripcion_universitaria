import { JSDOM, VirtualConsole } from 'jsdom'
import { readdirSync } from 'node:fs'
import { pathToFileURL } from 'node:url'

const archivoJS = readdirSync('../frontend/dist/assets').find((a) => a.endsWith('.js'))
const urlJS = pathToFileURL(`../frontend/dist/assets/${archivoJS}`).href
const errores = []
const originalError = console.error
const originalWarn = console.warn
console.error = (...a) => { errores.push(a.map(String).join(' ')); originalError(...a) }
console.warn = (...a) => { errores.push(a.map(String).join(' ')); originalWarn(...a) }

function crearEntorno(rol) {
  const consola = new VirtualConsole()
  consola.on('jsdomError', (e) => errores.push(e.message))
  const dom = new JSDOM('<!doctype html><html><body><div id="app"></div></body></html>', {
    url: 'http://127.0.0.1:8000/', pretendToBeVisual: true, virtualConsole: consola,
  })
  for (const clave of ['window', 'document', 'localStorage', 'Element', 'SVGElement', 'Node', 'MutationObserver', 'HTMLElement', 'Event', 'CustomEvent', 'Document']) {
    global[clave] = dom.window[clave]
  }
  dom.window.confirm = () => true
  dom.window.alert = () => {}
  dom.window.HTMLAnchorElement.prototype.click = function () {}
  global.confirm = dom.window.confirm
  const llamadas = []
  global.URL.createObjectURL = () => 'blob:prueba'
  global.URL.revokeObjectURL = () => {}
  global.fetch = async (url, opciones = {}) => {
    llamadas.push({ url, metodo: opciones.method || 'GET', cuerpo: opciones.body ? JSON.parse(opciones.body) : null })
    const datos = responder(url, rol)
    return { ok: true, status: 200, json: async () => datos, text: async () => JSON.stringify(datos), blob: async () => new dom.window.Blob(['a,b']), headers: { get: () => 'application/json' } }
  }
  localStorage.setItem('siu_token', 'token')
  localStorage.setItem('siu_user', JSON.stringify({ nombre: 'Prueba', rol }))
  globalThis.__llamadas = llamadas
  return { dom, llamadas }
}

function responder(url, rol) {
  if (url.includes('/auth/me')) return { id: 1, email: 'p@e.com', nombre: 'Prueba', rol, activo: true }
  if (url.includes('/admin/dashboard')) return { estudiantes_activos: 1, docentes: 1, grupos_periodo_activo: 2, inscripciones_activas: 0, grupos_llenos: 0 }
  if (url.includes('/facultades')) return url.includes('POST') ? { id: 2 } : [{ id: 1, nombre: 'Ciencias' }]
  if (url.includes('/carreras')) return [{ id: 1, nombre: 'Sistemas', facultad: 'Ciencias', duracion_semestres: 10 }]
  if (url.includes('/materias')) return [{ id: 1, codigo: 'MAT101', nombre: 'Calculo I', creditos: 5 }]
  if (url.includes('/aulas')) return [{ id: 1, nombre: 'A-101', capacidad: 40 }]
  if (url.includes('/periodos')) return [{ id: 1, nombre: '2027-I', activo: false, fecha_inicio: '2027-03-01', fecha_fin: '2027-07-15' }]
  if (url.includes('/estudiantes')) return [{ id: 1, usuario_id: 2, codigo: 'EST-1', cedula: '123', nombres: 'Ana', apellidos: 'Perez', carrera: 'Sistemas', estado: 'activo' }]
  if (url.includes('/docentes')) return [{ id: 1, usuario_id: 3, cedula: '456', nombres: 'Carlos', apellidos: 'Mendoza', especialidad: 'Programacion', email: 'd@e.com' }]
  if (url.includes('/grupos/1/inscritos')) return [{ inscripcion_id: 1, codigo: 'EST-1', estudiante: 'Ana Perez', cedula: '123', estado: 'inscrito', nota_final: null, puede_retirar: true }]
  if (url.includes('/grupos/1/horarios')) return [{ id: 1, dia_semana: 1, hora_inicio: '08:00', hora_fin: '10:00' }]
  if (url.includes('/grupos')) return [{ id: 1, grupo_id: 1, materia_codigo: 'MAT101', materia: 'Calculo I', paralelo: 'A', periodo: '2027-I', docente: 'Carlos Mendoza', aula: 'A-101', inscritos: 0, cupos_disponibles: 30 }]
  if (url.includes('/admin/auditoria')) return []
  if (url.includes('/reportes/ocupacion')) return []
  if (url.includes('/estudiante/resumen')) return { periodo: { nombre: '2027-I' }, inscripciones_abiertas: true, creditos_inscritos: 0, max_creditos: 24, materias_inscritas: 0, fecha_inicio: '2026-12-01', fecha_fin: '2027-02-28' }
  if (url.includes('/estudiante/oferta')) return [{ grupo_id: 1, materia_codigo: 'MAT101', materia: 'Calculo I', creditos: 5, semestre: 1, paralelo: 'A', docente: 'Carlos', aula: 'A-101', horarios: [], cupos_disponibles: 10, razones: [], puede_inscribirse: true, ya_inscrito: false, ya_aprobada: false }]
  if (url.includes('/estudiante/inscripciones')) return [{ inscripcion_id: 1, materia_codigo: 'MAT101', materia: 'Calculo I', paralelo: 'A', docente: 'Carlos', estado: 'inscrito', nota_final: null, puede_retirar: true }]
  if (url.includes('/estudiante/historial')) return { periodos: [], promedio: 80, creditos_aprobados: 5, avance: 0.5 }
  if (url.includes('/estudiante/horario')) return []
  if (url.includes('/docente/grupos/1/inscritos')) return [{ inscripcion_id: 1, codigo: 'EST-1', estudiante: 'Ana Perez', cedula: '123', estado: 'inscrito', nota_final: null }]
  if (url.includes('/docente/grupos')) return [{ id: 1, materia_codigo: 'MAT101', materia: 'Calculo I', periodo: '2027-I', paralelo: 'A', inscritos: 1, cupos_disponibles: 9 }]
  if (url.includes('/docente/horario')) return []
  return { mensaje: 'ok' }
}

const esperar = (ms = 70) => new Promise((r) => setTimeout(r, ms))
const boton = (texto) => [...document.querySelectorAll('button')].find((b) => b.textContent.trim() === texto)
const pulsar = async (texto, ms = 90) => {
  const b = boton(texto)
  if (!b) { errores.push(`No existe botón: ${texto}`); return false }
  b.click()
  await esperar(ms)
  return true
}
const control = (nombre) => document.querySelector(`[name="${nombre}"]`)
const escribir = async (nombre, valor, evento = 'input') => {
  const c = control(nombre)
  c.value = valor
  c.dispatchEvent(new Event(evento, { bubbles: true }))
  await esperar(40)
}
const hayLlamada = (llamadas, url, metodo) => llamadas.some((l) => l.url.includes(url) && (!metodo || l.metodo === metodo))

async function probarAdmin() {
  const { llamadas } = crearEntorno('administrador')
  await import(urlJS)
  await esperar(120)
  console.log('ADMIN - panel:', document.getElementById('app').textContent.includes('Dashboard'))

  await pulsar('Facultades')
  await pulsar('Nuevo')
  console.log('ADMIN - modal Nuevo abre:', Boolean(document.querySelector('.modal')))
  console.log('ADMIN - Guardar inicia deshabilitado:', boton('Guardar')?.disabled === true)
  await escribir('nombre', 'Medicina')
  console.log('ADMIN - Guardar habilita al escribir:', boton('Guardar')?.disabled === false)
  await pulsar('Guardar')
  console.log('ADMIN - POST /facultades:', hayLlamada(llamadas, '/facultades', 'POST'))
  console.log('ADMIN - modal cierra:', !document.querySelector('.modal'))

  await pulsar('Editar')
  await escribir('nombre', 'Ciencias Exactas')
  await pulsar('Guardar')
  console.log('ADMIN - PUT /facultades/1:', hayLlamada(llamadas, '/facultades/1', 'PUT'))

  await pulsar('Eliminar')
  console.log('ADMIN - DELETE /facultades/1:', hayLlamada(llamadas, '/facultades/1', 'DELETE'))

  await pulsar('Periodos')
  await pulsar('Activar')
  console.log('ADMIN - POST activar periodo:', hayLlamada(llamadas, '/periodos/1/activar', 'POST'))

  await pulsar('Estudiantes')
  await pulsar('Reset contraseña')
  await escribir('nueva', 'Clave1234')
  await pulsar('Guardar')
  console.log('ADMIN - POST reset-password:', hayLlamada(llamadas, '/usuarios/2/reset-password', 'POST'))

  await pulsar('Cambiar estado')
  await escribir('estado', 'inactivo', 'change')
  await pulsar('Guardar')
  console.log('ADMIN - PATCH estado estudiante:', hayLlamada(llamadas, '/estudiantes/1/estado', 'PATCH'))

  await pulsar('Materias')
  await pulsar('Prerrequisitos')
  console.log('ADMIN - vista prerrequisitos:', hayLlamada(llamadas, '/materias/1/prerrequisitos'))

  await pulsar('Grupos y horarios')
  await pulsar('Horarios')
  console.log('ADMIN - vista horarios:', hayLlamada(llamadas, '/grupos/1/horarios'))
  await pulsar('Grupos y horarios')
  await pulsar('Inscritos')
  await pulsar('Retirar')
  console.log('ADMIN - PATCH retiro:', hayLlamada(llamadas, '/admin/inscripciones/1/retirar', 'PATCH'))

  await pulsar('Reportes')
  await pulsar('Exportar CSV')
  console.log('ADMIN - reportes CSV sin error: OK')

  await pulsar('Auditoría')
  console.log('ADMIN - auditoría:', hayLlamada(llamadas, '/admin/auditoria'))
}

async function probarEstudiante() {
  crearEntorno('estudiante')
  const llamadas = globalThis.__llamadas
  await import(urlJS)
  await esperar(200)
  console.log('ESTUDIANTE - menú renderizado:', document.body.textContent.includes('Oferta de materias'))
  await pulsar('Oferta de materias')
  await pulsar('Inscribirme')
  console.log('ESTUDIANTE - POST inscripción:', hayLlamada(llamadas, '/estudiante/inscripciones', 'POST'))
  await pulsar('Mis inscripciones')
  await pulsar('Retirarme')
  console.log('ESTUDIANTE - PATCH retiro:', hayLlamada(llamadas, '/estudiante/inscripciones/1/retirar', 'PATCH'))
}

async function probarDocente() {
  crearEntorno('docente')
  const llamadas = globalThis.__llamadas
  await import(urlJS)
  await esperar(150)
  await pulsar('Inscritos y notas')
  const nota = document.querySelector('input.nota-input')
  if (nota) { nota.value = '75'; nota.dispatchEvent(new Event('input', { bubbles: true })) }
  await esperar(50)
  await pulsar('Guardar notas')
  console.log('DOCENTE - PUT notas:', hayLlamada(llamadas, '/notas', 'PUT'))
}

const rol = process.argv[2] || 'admin'
if (rol === 'admin') await probarAdmin()
else if (rol === 'estudiante') await probarEstudiante()
else if (rol === 'docente') await probarDocente()
console.log('ERRORES DE CONSOLA:', errores.length)
for (const e of errores.slice(0, 10)) console.log('  -', e.slice(0, 180))
