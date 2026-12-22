import { useEffect, useRef, useState } from 'react'
import * as THREE from 'three'
import { OrbitControls } from 'three/addons/controls/OrbitControls.js'
import { useNavigate } from 'react-router'
import { RiskLegend } from './viz'

export { cycle as cycleIds } from './architectureData'
import { getRepositoryData } from './catalog'
import { useRepositoryData } from './RepositoryData'
export const spatialNodes = getRepositoryData('payment-service').spatialNodes

type Props = { selected: string | null; onSelect: (id: string) => void; visible: Set<string>; related: Set<string>; cycles: boolean; hotspots: boolean; pulse: boolean; metric: string; compact?: boolean; command: { action: string; serial: number } }

export default function ArchitectureScene(props: Props) {
  const { spatialNodes, graphEdges, archNodes, debts, cycleIds } = useRepositoryData()
  const host = useRef<HTMLDivElement>(null)
  const labels = useRef(new Map<string, HTMLButtonElement>())
  const guides = useRef(new Map<string, SVGLineElement>())
  const current = useRef(props)
  current.current = props
  const [failed, setFailed] = useState(false)
  useEffect(() => {
    const container = host.current!
    let renderer: THREE.WebGLRenderer
    try { renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true }) } catch { setFailed(true); return }
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2))
    renderer.setClearColor(0x1a1428, 0)
    renderer.shadowMap.enabled = true
    renderer.shadowMap.type = THREE.PCFShadowMap
    container.prepend(renderer.domElement)
    const scene = new THREE.Scene()
    scene.fog = new THREE.FogExp2(0x1a1428, 0.011)
    const camera = new THREE.PerspectiveCamera(42, 1, 0.1, 160)
    camera.position.set(19, 23, 27)
    const controls = new OrbitControls(camera, renderer.domElement)
    controls.enableDamping = !window.matchMedia('(prefers-reduced-motion: reduce)').matches
    controls.minDistance = 9
    controls.maxDistance = 90
    controls.maxPolarAngle = Math.PI / 2.15
    controls.mouseButtons.LEFT = THREE.MOUSE.PAN
    controls.mouseButtons.RIGHT = THREE.MOUSE.ROTATE
    controls.target.set(0, 0, 0)
    scene.add(new THREE.AmbientLight(0xbfa8df, 2.2))
    const key = new THREE.DirectionalLight(0xeee5fb, 4)
    key.position.set(-6, 18, 8)
    key.castShadow = true
    key.shadow.mapSize.set(2048, 2048)
    key.shadow.camera.left = key.shadow.camera.bottom = -20
    key.shadow.camera.right = key.shadow.camera.top = 20
    scene.add(key)
    const purple = new THREE.PointLight(0x906cc3, 100, 35)
    purple.position.set(0, 5, 0)
    scene.add(purple)
    const floor = new THREE.Mesh(new THREE.PlaneGeometry(80, 80), new THREE.ShadowMaterial({ opacity: 0.28 }))
    floor.rotation.x = -Math.PI / 2
    floor.position.y = -0.45
    floor.receiveShadow = true
    scene.add(floor)
    const grid = new THREE.GridHelper(60, 60, 0x443354, 0x2a2139)
    grid.position.y = -0.42
    const gridMaterial = grid.material as THREE.Material
    gridMaterial.transparent = true
    gridMaterial.opacity = 0.35
    scene.add(grid)
    const meshes = spatialNodes.map((node) => {
      const size = node.type === 'repository' ? 1.6 : node.type === 'module' ? 0.85 : node.type === 'file' ? 0.58 : 0.28
      const material = new THREE.MeshStandardMaterial({ color: 0x7043b0, metalness: 0.65, roughness: 0.3, emissive: 0x511b9d, emissiveIntensity: 0.3, transparent: true })
      const geometry = node.type === 'leaf' ? new THREE.OctahedronGeometry(size) : new THREE.CylinderGeometry(size, size, size * 0.62, node.type === 'file' ? 4 : 6)
      const mesh = new THREE.Mesh(geometry, material)
      mesh.position.fromArray(node.position)
      mesh.castShadow = true
      mesh.receiveShadow = true
      scene.add(mesh)
      const rim = new THREE.LineSegments(new THREE.EdgesGeometry(geometry), new THREE.LineBasicMaterial({ color: 0xbfa8df, transparent: true, opacity: 0.5 }))
      mesh.add(rim)
      const ring = new THREE.Mesh(new THREE.TorusGeometry(size * 1.4, 0.025, 8, 64), new THREE.MeshBasicMaterial({ color: 0xbfa8df, transparent: true, opacity: 0.6 }))
      ring.rotation.x = Math.PI / 2
      ring.position.y = -size * 0.35
      mesh.add(ring)
      return { node, mesh, material, ring, rim }
    })
    const beams = graphEdges.map((edge, index) => {
      const from = new THREE.Vector3().fromArray(spatialNodes.find((node) => node.id === edge.from)!.position)
      const to = new THREE.Vector3().fromArray(spatialNodes.find((node) => node.id === edge.to)!.position)
      const middle = from.clone().lerp(to, 0.5)
      middle.y += edge.hierarchy ? 0.3 : 2.8 + index % 3 * 0.4
      const curve = new THREE.QuadraticBezierCurve3(from, middle, to)
      const material = new THREE.MeshBasicMaterial({ color: edge.hierarchy ? 0x7043b0 : 0xbfa8df, transparent: true, opacity: 0.4 })
      const mesh = new THREE.Mesh(new THREE.TubeGeometry(curve, 36, edge.hierarchy ? 0.023 : 0.035, 6, false), material)
      const particle = new THREE.Mesh(new THREE.SphereGeometry(0.065, 8, 8), new THREE.MeshBasicMaterial({ color: 0xeee5fb }))
      scene.add(mesh, particle)
      return { edge, curve, material, mesh, particle, offset: index * 0.19 }
    })
    const selection = new THREE.Mesh(new THREE.TorusGeometry(1.05, 0.025, 8, 80), new THREE.MeshBasicMaterial({ color: 0xeee5fb }))
    selection.rotation.x = Math.PI / 2
    scene.add(selection)
    const raycaster = new THREE.Raycaster()
    let hovered: string | null = null
    let pointerStart = { x: 0, y: 0 }
    const pick = (event: PointerEvent) => {
      const bounds = renderer.domElement.getBoundingClientRect()
      raycaster.setFromCamera(new THREE.Vector2((event.clientX - bounds.left) / bounds.width * 2 - 1, -(event.clientY - bounds.top) / bounds.height * 2 + 1), camera)
      const hit = raycaster.intersectObjects(meshes.filter(({ mesh }) => mesh.visible).map(({ mesh }) => mesh), false)[0]
      return meshes.find(({ mesh }) => mesh === hit?.object)?.node.id ?? null
    }
    const pointerMove = (event: PointerEvent) => { hovered = pick(event); renderer.domElement.style.cursor = hovered ? 'pointer' : 'grab' }
    const pointerDown = (event: PointerEvent) => { pointerStart = { x: event.clientX, y: event.clientY } }
    const pointerUp = (event: PointerEvent) => { if (event.button === 0 && Math.hypot(event.clientX - pointerStart.x, event.clientY - pointerStart.y) < 5) { const id = pick(event); if (id) current.current.onSelect(id) } }
    const pointerLeave = () => { hovered = null }
    renderer.domElement.addEventListener('pointermove', pointerMove)
    renderer.domElement.addEventListener('pointerdown', pointerDown)
    renderer.domElement.addEventListener('pointerup', pointerUp)
    renderer.domElement.addEventListener('pointerleave', pointerLeave)
    const home = () => { camera.position.set(19, 23, 27).multiplyScalar(Math.max(1, 0.96 / camera.aspect)); controls.target.set(0, 0, 0) }
    const resize = () => { const { width, height } = container.getBoundingClientRect(); renderer.setSize(width, height); camera.aspect = width / height; camera.updateProjectionMatrix() }
    const observer = new ResizeObserver(resize)
    observer.observe(container)
    resize()
    home()
    let frame = 0
    let lastCommand = -1
    let inView = true
    const visibility = new IntersectionObserver(([entry]) => { inView = entry.isIntersecting })
    visibility.observe(container)
    const reduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches
    const draw = (time: number) => {
      if (!inView || document.hidden) { frame = requestAnimationFrame(draw); return }
      const state = current.current
      const placed: { left: number; top: number; right: number; bottom: number }[] = []
      if (state.command.serial !== lastCommand) {
        lastCommand = state.command.serial
        if (state.command.action === 'reset') home()
        if (state.command.action === 'in' || state.command.action === 'out') camera.position.sub(controls.target).multiplyScalar(state.command.action === 'in' ? 0.8 : 1.25).add(controls.target)
        if (state.command.action === 'focus' && state.selected) { const position = spatialNodes.find((node) => node.id === state.selected)!.position; controls.target.fromArray(position); camera.position.copy(controls.target).add(new THREE.Vector3(8, 12, 15)) }
      }
      controls.update()
      ;[...meshes].sort((first, second) => (second.node.id === state.selected ? 4 : second.node.type === 'repository' ? 3 : second.node.type === 'module' ? 2 : 1) - (first.node.id === state.selected ? 4 : first.node.type === 'repository' ? 3 : first.node.type === 'module' ? 2 : 1)).forEach(({ node, mesh, material, rim, ring }) => {
        const relevant = !state.selected || state.related.has(node.id)
        const visible = state.visible.has(node.id)
        mesh.visible = visible
        material.opacity = relevant ? 1 : 0.28
        const data = archNodes.find((item) => item.id === node.id)
        const danger = state.hotspots && data && ['Critical', 'High'].includes(data.risk)
        const debt = debts.find((item) => item.id === data?.debt)
        const level = (value?: string) => value === 'High' ? 1 : value === 'Medium' ? 0.55 : 0.15
        const metricValue = data ? state.metric === 'Complexity' ? data.cx / 30 : state.metric === 'Churn' ? data.churn / 100 : state.metric === 'Impact' ? level(debt?.impact) : state.metric === 'Effort' ? level(debt?.effort) : state.metric === 'Bugs' ? (debt?.bugfix ?? 0) / 15 : state.metric === 'Code smells' ? (debt?.smells ?? 0) / 10 : (data.risk === 'Critical' ? 1 : data.risk === 'High' ? 0.8 : 0.3) : 0
        const semantic = debt?.status === 'Resolved' ? 0x4fd8a4 : data?.risk === 'Critical' ? 0xff6b81 : data?.risk === 'High' ? 0xff9f5a : data?.risk === 'Medium' ? 0xf2d15c : 0x5cc8ff
        material.color.set(node.id === state.selected ? 0x906cc3 : data ? semantic : node.type === 'repository' ? 0x906cc3 : 0x7043b0)
        material.emissiveIntensity = node.id === state.selected || node.id === hovered ? 0.95 : 0.15 + metricValue * 0.65
        ;(rim.material as THREE.LineBasicMaterial).opacity = relevant ? 0.7 : 0.15
        ring.visible = node.type === 'repository' || node.id === state.selected || !!danger
        ;(ring.material as THREE.MeshBasicMaterial).color.set(danger ? 0xf2d15c : 0xbfa8df)
        const label = labels.current.get(node.id)
        if (label) {
          const point = mesh.position.clone().add(new THREE.Vector3(0, node.type === 'repository' ? 1.4 : 0.65, 0)).project(camera)
          const labelWidth = Math.min(container.clientWidth - 24, node.id.length * (node.type === 'repository' ? 7 : 6) + 26)
          const labelHeight = node.type === 'repository' || node.type === 'module' || node.id === state.selected ? 40 : 26
          const screenX = Math.max(labelWidth / 2 + 8, Math.min(container.clientWidth - labelWidth / 2 - 8, (point.x * 0.5 + 0.5) * container.clientWidth))
          let screenY = Math.max(88, Math.min(container.clientHeight - 80, (-point.y * 0.5 + 0.5) * container.clientHeight))
          const show = visible && point.z < 1 && point.z > -1 && (!state.compact || node.type === 'repository' || node.type === 'module' || node.id === state.selected) && (!state.selected || relevant || node.type === 'repository' || node.type === 'module' || node.id === hovered)
          let box = { left: screenX - labelWidth / 2, top: screenY - labelHeight, right: screenX + labelWidth / 2, bottom: screenY }
          if (show) {
            for (let attempt = 0; attempt < 6 && placed.some((other) => box.left < other.right + 6 && box.right > other.left - 6 && box.top < other.bottom + 4 && box.bottom > other.top - 4); attempt++) {
              screenY = Math.max(88, Math.min(container.clientHeight - 64, screenY + (attempt % 2 === 0 ? 1 : -1) * 24 * (attempt + 1)))
              box = { ...box, top: screenY - labelHeight, bottom: screenY }
            }
            placed.push(box)
          }
          label.style.transform = `translate(${screenX}px, ${screenY}px) translate(-50%, -100%)`
          label.style.opacity = relevant ? '1' : '0.38'
          label.style.display = show ? 'block' : 'none'
          label.style.zIndex = node.id === state.selected ? '4' : '2'
          const guide = guides.current.get(node.id)
          if (guide) {
            const anchor = mesh.position.clone().project(camera)
            guide.setAttribute('x1', String((anchor.x * 0.5 + 0.5) * container.clientWidth))
            guide.setAttribute('y1', String((-anchor.y * 0.5 + 0.5) * container.clientHeight))
            guide.setAttribute('x2', String(screenX))
            guide.setAttribute('y2', String(screenY))
            guide.style.display = show ? 'block' : 'none'
          }
        }
        if (node.id === state.selected) selection.position.copy(mesh.position).add(new THREE.Vector3(0, -0.35, 0))
      })
      selection.visible = !!state.selected && state.visible.has(state.selected)
      beams.forEach(({ edge, material, mesh, particle, curve, offset }) => {
        const relevant = !state.selected || (state.related.has(edge.from) && state.related.has(edge.to))
        const isCycle = !edge.hierarchy && cycleIds.includes(edge.from) && cycleIds.includes(edge.to)
        mesh.visible = state.visible.has(edge.from) && state.visible.has(edge.to)
        material.color.set(isCycle && state.cycles ? 0xf2d15c : edge.hierarchy ? 0x7043b0 : 0xcfbde8)
        material.opacity = relevant ? (isCycle && state.cycles ? 0.75 : 0.45) : 0.065
        particle.visible = mesh.visible && state.pulse && relevant && !edge.hierarchy && !reduced
        if (isCycle && state.cycles) {
          const cycleIndex = cycleIds.indexOf(edge.from)
          const phase = (time / 4200) % 3
          particle.visible = particle.visible && Math.floor(phase) === cycleIndex
          particle.position.copy(curve.getPoint(phase % 1))
        } else particle.position.copy(curve.getPoint((time / 4200 + offset) % 1))
      })
      renderer.render(scene, camera)
      frame = requestAnimationFrame(draw)
    }
    frame = requestAnimationFrame(draw)
    return () => {
      cancelAnimationFrame(frame)
      observer.disconnect()
      visibility.disconnect()
      controls.dispose()
      renderer.domElement.removeEventListener('pointermove', pointerMove)
      renderer.domElement.removeEventListener('pointerdown', pointerDown)
      renderer.domElement.removeEventListener('pointerup', pointerUp)
      renderer.domElement.removeEventListener('pointerleave', pointerLeave)
      scene.traverse((object) => { if (object instanceof THREE.Mesh || object instanceof THREE.LineSegments) { object.geometry.dispose(); const materials = Array.isArray(object.material) ? object.material : [object.material]; materials.forEach((material) => material.dispose()) } })
      renderer.dispose()
      renderer.domElement.remove()
    }
  }, [spatialNodes, graphEdges])
  return <div ref={host} className={`architecture-scene ${props.compact ? 'compact' : ''}`} aria-label="Interactive three-dimensional repository architecture">
    {!failed && <svg className="architecture-guides" aria-hidden="true">{spatialNodes.map((node) => <line key={node.id} ref={(element) => { if (element) guides.current.set(node.id, element); else guides.current.delete(node.id) }} />)}</svg>}
    {failed ? <div className="absolute inset-0 overflow-auto p-8"><p className="mb-4 text-fg2">3D rendering is unavailable. Explore the same architecture through its nodes</p><div className="flex flex-wrap gap-3">{spatialNodes.filter((node) => props.visible.has(node.id)).map((node) => <button key={node.id} className="btn btn-secondary sm" onClick={() => props.onSelect(node.id)}>{node.id}</button>)}</div></div> : spatialNodes.map((node) => <button key={node.id} ref={(element) => { if (element) labels.current.set(node.id, element); else labels.current.delete(node.id) }} className={`architecture-label ${node.type} ${props.selected === node.id ? 'is-selected' : ''}`} onClick={() => props.onSelect(node.id)} title={`${node.type}: ${node.id}`} aria-label={`${node.type} ${node.id} · ${archNodes.find((entry) => entry.id === node.id)?.risk ?? 'Structural'} · select to inspect relationships`} aria-pressed={props.selected === node.id}><span>{node.id}{node.type === 'file' || node.type === 'leaf' ? '.java' : ''}</span>{(node.type === 'repository' || node.type === 'module' || node.id === props.selected) && <small>{node.id === props.selected ? 'SELECTED · ' + (node.type === 'repository' ? 'REPOSITORY' : node.type === 'module' ? 'MODULE' : node.id.includes('Service') ? 'SERVICE FILE' : 'ARTIFACT') : node.type === 'repository' ? 'REPOSITORY CORE' : 'MODULE'}</small>}</button>)}
  </div>
}

export function ArchitectureLegend() {
  return <><RiskLegend /><div className="map-legend"><span>⬡ Large = repository core</span><span>⬡ Medium = module</span><span>⬡ Small = service / component file</span><span>◇ Tiny = implementation artifact</span><span>◎ Outline = selected / hotspot</span></div><p className="map-context">Purple = structural core / selection · yellow beam = architecture cycle · branch = containment · curved beam = directed dependency, pulse travels toward the dependency · position = module hierarchy, depth is not a risk metric · select a node to inspect relationships</p></>
}

export function ArchitecturePreview({ selected = null }: { selected?: string | null }) {
  const { repository, spatialNodes, architectureEdges } = useRepositoryData()
  const navigate = useNavigate()
  const visible = new Set(spatialNodes.map((node) => node.id))
  const related = selected ? new Set([selected, repository.name, spatialNodes.find((node) => node.id === selected)?.module ?? '', ...architectureEdges.filter(([from, to]) => from === selected || to === selected).flat()]) : visible
  return <><div className="architecture-stage rounded-xl border border-line"><ArchitectureScene compact selected={selected} onSelect={(id) => navigate(`/app/architecture?node=${encodeURIComponent(id)}`)} visible={visible} related={related} cycles hotspots pulse metric="Risk" command={{ action: 'reset', serial: 0 }} /></div><ArchitectureLegend /></>
}
