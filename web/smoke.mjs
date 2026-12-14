import { JSDOM } from 'jsdom'
import { readdirSync } from 'node:fs'
import { pathToFileURL } from 'node:url'

const dom = new JSDOM('<!doctype html><html><body><div id="app"></div></body></html>', {
  url: 'http://127.0.0.1:8000/',
  pretendToBeVisual: true,
})
global.window = dom.window
global.document = dom.window.document
global.localStorage = dom.window.localStorage
global.Element = dom.window.Element
global.SVGElement = dom.window.SVGElement
global.Node = dom.window.Node
global.MutationObserver = dom.window.MutationObserver
global.HTMLElement = dom.window.HTMLElement
global.Event = dom.window.Event
global.CustomEvent = dom.window.CustomEvent

const llamadas = []
const responder = (datos) => ({ ok: true, status: 200, json: async () => datos, headers: { get: () => 'application/json' } })
global.fetch = async (url, opciones = {}) => {
  llamadas.push(url)
  if (url.includes('/auth/me')) return responder({ id: 1, rol: 'administrador', nombre: 'Admin', email: 'a@b.c', activo: true })
  if (url.includes('/admin/dashboard')) return responder({ estudiantes_activos: 1, docentes: 1, grupos_periodo_activo: 2, inscripciones_activas: 0, grupos_llenos: 0 })
  if (url.includes('/materias')) return responder([{ id: 1, codigo: 'MAT101', nombre: 'Cálculo I', creditos: 5 }])
  return responder([])
}

localStorage.setItem('siu_token', 'token-prueba')
localStorage.setItem('siu_user', JSON.stringify({ nombre: 'Admin', rol: 'administrador' }))

const assets = readdirSync('../frontend/dist/assets')
const js = assets.find((a) => a.endsWith('.js'))
await import(pathToFileURL(`../frontend/dist/assets/${js}`).href)
await new Promise((r) => setTimeout(r, 100))

const app = document.getElementById('app')
console.log('app renderizada:', app.innerHTML.includes('Dashboard'))
const botonMaterias = [...document.querySelectorAll('#menu button, nav button, aside button')].find((b) => b.textContent.trim() === 'Materias')
botonMaterias.click()
await new Promise((r) => setTimeout(r, 80))
const buscador = document.querySelector('.toolbar input')
console.log('buscador presente:', Boolean(buscador))
llamadas.length = 0
buscador.value = 'MAT101'
buscador.dispatchEvent(new dom.window.Event('input', { bubbles: true }))
await new Promise((r) => setTimeout(r, 80))
console.log('debounce (sin llamada inmediata):', llamadas.length === 0)
await new Promise((r) => setTimeout(r, 400))
console.log('buscador con q:', llamadas.some((u) => u.includes('/materias?q=MAT101')))
console.log('tabla actualizada:', app.innerHTML.includes('Cálculo I'))
