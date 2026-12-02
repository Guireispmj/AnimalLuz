import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { MapContainer, TileLayer, GeoJSON, useMap } from 'react-leaflet';
import L from 'leaflet';
import 'leaflet/dist/leaflet.css';
import './leaflet-dark.css';
import { bboxPolygon, union as turfUnion, difference as turfDifference } from '@turf/turf';

const DEFAULT_FILTROS = {
  inicio: '',
  fim: '',
  secretaria_id: '',
  setor_id: '',
  tipo_id: '',
  status: '',
  bairro: ''
};

const DEFAULT_PANEL_POSITION = { top: 32, left: 32 };

const CONTROL_STYLE = {
  borderRadius: 12,
  border: '1px solid rgba(148, 163, 184, 0.45)',
  backgroundColor: 'rgba(15, 23, 42, 0.9)',
  color: '#f8fafc',
  padding: '0.65rem 0.9rem',
  fontSize: '0.95rem'
};

const LABEL_STYLE = {
  display: 'flex',
  flexDirection: 'column',
  gap: 6,
  fontSize: 11,
  letterSpacing: '0.12em',
  textTransform: 'uppercase',
  color: '#cbd5f5',
  fontWeight: 600
};

const API_BASE = import.meta?.env?.VITE_API_BASE || 'http://10.250.50.12:5505';

// Remove acentos para comparação simples
const normalize = (s) => (s || '')
  .normalize('NFD')
  .replace(/\p{Diacritic}+/gu, '')
  .toLowerCase()
  .trim();

const hashCode = (str) => {
  let h = 0;
  for (let i = 0; i < str.length; i++) h = (Math.imul(31, h) + str.charCodeAt(i)) | 0;
  return h;
};

const palette = ['#4F46E5', '#22C55E', '#EF4444', '#EAB308', '#0EA5E9', '#A855F7', '#14B8A6', '#F97316'];
const getColor = (key) => palette[Math.abs(hashCode(key)) % palette.length];

function FitToPerimeter({ perimetro }) {
  const map = useMap();
  useEffect(() => {
    if (!perimetro) return;
    const gj = L.geoJSON(perimetro);
    map.fitBounds(gj.getBounds(), { padding: [20, 20] });
  }, [perimetro, map]);
  return null;
}

export default function MapaDashboard() {
  const [bairrosGeo, setBairrosGeo] = useState(null);
  const [perimetroGeo, setPerimetroGeo] = useState(null);
  const [contagemBairros, setContagemBairros] = useState({});
  const [bairroSelecionado, setBairroSelecionado] = useState('');
  const [selectedResumo, setSelectedResumo] = useState(null);
  const [filtros, setFiltros] = useState(() => ({ ...DEFAULT_FILTROS }));
  const [opcoes, setOpcoes] = useState({ secretarias: [], setores: [], tipos: [], status: [], bairros: [], periodo: { inicio: '', fim: '' } });
  const [panelPosition, setPanelPosition] = useState(() => ({ ...DEFAULT_PANEL_POSITION }));
  const [isDragging, setIsDragging] = useState(false);
  const dragOriginRef = useRef(null);

  const handlePointerMove = useCallback((event) => {
    if (!dragOriginRef.current) return;
    event.preventDefault();
    const { startX, startY, startTop, startLeft } = dragOriginRef.current;
    const dx = event.clientX - startX;
    const dy = event.clientY - startY;
    const maxTop = Math.max(8, window.innerHeight - 240);
    const maxLeft = Math.max(8, window.innerWidth - 360);
    setPanelPosition({
      top: Math.min(Math.max(8, startTop + dy), maxTop),
      left: Math.min(Math.max(8, startLeft + dx), maxLeft)
    });
  }, []);

  const handlePointerUp = useCallback(() => {
    dragOriginRef.current = null;
    setIsDragging(false);
    window.removeEventListener('pointermove', handlePointerMove);
    window.removeEventListener('pointerup', handlePointerUp);
  }, [handlePointerMove]);

  const handlePointerDown = useCallback((event) => {
    event.preventDefault();
    dragOriginRef.current = {
      startX: event.clientX,
      startY: event.clientY,
      startTop: panelPosition.top,
      startLeft: panelPosition.left
    };
    setIsDragging(true);
    window.addEventListener('pointermove', handlePointerMove);
    window.addEventListener('pointerup', handlePointerUp);
  }, [handlePointerMove, handlePointerUp, panelPosition]);

  const resetPanelPosition = useCallback(() => {
    setPanelPosition({ ...DEFAULT_PANEL_POSITION });
  }, []);

  const resetFiltros = useCallback(() => {
    setFiltros({ ...DEFAULT_FILTROS });
    setBairroSelecionado('');
  }, []);

  useEffect(() => {
    return () => {
      window.removeEventListener('pointermove', handlePointerMove);
      window.removeEventListener('pointerup', handlePointerUp);
    };
  }, [handlePointerMove, handlePointerUp]);

  useEffect(() => {
    // Carrega GeoJSONs
    fetch(`${API_BASE}/static/maps/geo/Bairros_Corrigido.geojson`).then(r => r.json()).then(setBairrosGeo);
    fetch(`${API_BASE}/static/maps/geo/Perimetro_Urbano_VIGENTE.geojson`).then(r => r.json()).then(setPerimetroGeo);
    // Carrega opções de filtros
    fetch(`${API_BASE}/api/dashboard/filtros`).then(r => r.json()).then(setOpcoes);
  }, []);

  useEffect(() => {
    // Busca contagem por bairro (geral) com filtros atuais
    const params = new URLSearchParams();
    Object.entries(filtros).forEach(([k, v]) => { if (v) params.append(k, v); });
    // Não incluir 'bairro' aqui para manter o heat geral
    params.delete('bairro');
    fetch(`${API_BASE}/api/dashboard/por_bairro?${params.toString()}`)
      .then(r => r.json())
      .then(rows => {
        const map = {};
        rows.forEach(({ bairro, total }) => { map[normalize(bairro)] = total; });
        setContagemBairros(map);
      })
      .catch(() => setContagemBairros({}));
  }, [filtros.inicio, filtros.fim, filtros.secretaria_id, filtros.tipo_id, filtros.status, filtros.setor_id]);

  // Quando o bairro selecionado muda, atualize o filtro 'bairro' e busque resumo do bairro
  useEffect(() => {
    setFiltros((f) => ({ ...f, bairro: bairroSelecionado || '' }));
    if (!bairroSelecionado) { setSelectedResumo(null); return; }
    const params = new URLSearchParams();
    Object.entries({ ...filtros, bairro: bairroSelecionado }).forEach(([k, v]) => { if (v) params.append(k, v); });
    fetch(`${API_BASE}/api/dashboard/por_bairro?${params.toString()}`)
      .then(r => r.json())
      .then(rows => {
        const found = rows.find(r => normalize(r.bairro) === normalize(bairroSelecionado));
        setSelectedResumo(found || null);
      })
      .catch(() => setSelectedResumo(null));
  }, [bairroSelecionado]);

  const maskFeature = useMemo(() => {
    if (!perimetroGeo) return null;
    try {
      const world = bboxPolygon([-180, -90, 180, 90]);
      // Faz união do perímetro caso tenha múltiplas feições
      let merged = null;
      const feats = perimetroGeo.features || [perimetroGeo];
      if (!feats || feats.length === 0) return null;
      merged = feats.map(f => f).reduce((acc, cur) => (acc ? turfUnion(acc, cur) : cur), null);
      return turfDifference(world, merged);
    } catch (e) {
      console.error('Erro ao gerar máscara:', e);
      return null;
    }
  }, [perimetroGeo]);

  const styleBairro = (feature) => {
    const nome = feature?.properties?.NOME || feature?.properties?.nome || '';
    const key = normalize(nome);
    const total = contagemBairros[key] || 0;
    const selecionado = bairroSelecionado && key === normalize(bairroSelecionado);
    const color = selecionado ? '#38BDF8' : getColor(key);
    return {
      fillColor: selecionado ? '#38BDF8' : '#1E293B',
      color: selecionado ? '#0EA5E9' : '#0F172A',
      weight: selecionado ? 3 : 1,
      fillOpacity: selecionado ? 0.9 : Math.min(0.6, 0.35 + (total > 0 ? Math.log10(total + 1) / 2.5 : 0)),
      opacity: 1
    };
  };

  const onEachBairro = (feature, layer) => {
    const nome = feature?.properties?.NOME || feature?.properties?.nome || '';
    const key = normalize(nome);
    const total = contagemBairros[key] || 0;
    layer.bindTooltip(`${nome} — ${total}`, { permanent: true, direction: 'center', className: 'bairro-label' });
    layer.on('click', () => {
      setBairroSelecionado(nome);
      const bounds = layer.getBounds();
      if (layer._map) {
        layer._map.fitBounds(bounds, { padding: [40, 40], maxZoom: 15 });
      }
    });
  };

  const handleFiltroChange = (e) => {
    const { name, value } = e.target;
    setFiltros((f) => ({ ...f, [name]: value }));
  };

  return (
    <div className="mapa-dashboard-wrapper" style={{ position: 'relative', padding: 16, minHeight: '90vh' }}>
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 320px', gap: 16 }}>
        <div style={{ borderRadius: 24, overflow: 'hidden', background: '#020617', border: '1px solid rgba(148, 163, 184, 0.25)', boxShadow: '0 25px 70px rgba(2, 6, 23, 0.85)' }}>
          <div className="map-container" style={{ height: '78vh', width: '100%' }}>
            <MapContainer center={[-19.948, -44.337]} zoom={12} style={{ height: '100%', width: '100%' }} zoomControl={true} preferCanvas>
              {/* Opcional: base escura por baixo (pouco visível por causa da máscara) */}
              <TileLayer
                url="https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png"
                attribution="&copy; OpenStreetMap & Carto"
              />

              {/* Máscara preta global com um buraco do perímetro urbano */}
              {maskFeature && (
                <GeoJSON data={maskFeature} style={{ color: '#000', weight: 0, fillColor: '#0a0a0a', fillOpacity: 0.95, interactive: false }} />
              )}

              {/* Realce do perímetro (contorno sutil) */}
              {perimetroGeo && (
                <GeoJSON data={perimetroGeo} style={{ color: '#222', weight: 2, fillOpacity: 0 }} />
              )}

              {/* Bairros com cores e labels por cima */}
              {bairrosGeo && (
                <GeoJSON data={bairrosGeo} style={styleBairro} onEachFeature={onEachBairro} />
              )}

              <FitToPerimeter perimetro={perimetroGeo} />
            </MapContainer>
          </div>
        </div>

        <div style={{ color: '#e5e7eb', background: 'rgba(15, 23, 42, 0.92)', borderRadius: 20, padding: 20, border: '1px solid rgba(148, 163, 184, 0.35)', boxShadow: '0 15px 40px rgba(2, 6, 23, 0.45)' }}>
          <h3 style={{ marginTop: 0 }}>Foco</h3>
          {bairroSelecionado ? (
            <div>
              <div><strong>Bairro:</strong> {bairroSelecionado}</div>
              <div><strong>Total:</strong> {selectedResumo?.total ?? '—'}</div>
              <button onClick={() => setBairroSelecionado('')} style={{ marginTop: 8, borderRadius: 8, border: 'none', padding: '0.65rem 1rem', background: 'linear-gradient(135deg, #38bdf8, #0ea5e9)', color: '#0f172a', fontWeight: 600, cursor: 'pointer' }}>Limpar foco</button>
            </div>
          ) : (
            <div style={{ opacity: 0.8 }}>Nenhum bairro selecionado</div>
          )}
        </div>
      </div>

      <div
        className="floating-filters-panel"
        style={{
          position: 'absolute',
          top: panelPosition.top,
          left: panelPosition.left,
          width: 340,
          maxWidth: 'calc(100vw - 32px)',
          background: 'rgba(15, 23, 42, 0.95)',
          borderRadius: 22,
          padding: 18,
          border: '1px solid rgba(148, 163, 184, 0.4)',
          boxShadow: '0 20px 60px rgba(2, 6, 23, 0.65)',
          zIndex: 25
        }}
      >
        <div
          className="floating-filters-handle"
          onPointerDown={handlePointerDown}
          style={{
            cursor: isDragging ? 'grabbing' : 'grab',
            display: 'flex',
            justifyContent: 'space-between',
            alignItems: 'center',
            marginBottom: 12,
            gap: 12
          }}
        >
          <div>
            <p style={{ margin: 0, fontSize: 12, letterSpacing: '0.24em', textTransform: 'uppercase', color: '#93c5fd' }}>Filtros</p>
            <p style={{ margin: '2px 0 0', fontSize: 16, fontWeight: 600, color: '#f8fafc' }}>Ajuste o escopo do painel</p>
          </div>
          <span style={{ fontSize: 12, color: '#94a3b8' }}>{isDragging ? 'Posicionando...' : 'Arraste e solte'}</span>
        </div>

        <div style={{ display: 'grid', gap: 10 }}>
          <label style={LABEL_STYLE}>
            Início
            <input
              type="date"
              name="inicio"
              value={filtros.inicio}
              onChange={handleFiltroChange}
              min={opcoes.periodo?.inicio || ''}
              max={opcoes.periodo?.fim || ''}
              style={CONTROL_STYLE}
            />
          </label>
          <label style={LABEL_STYLE}>
            Fim
            <input
              type="date"
              name="fim"
              value={filtros.fim}
              onChange={handleFiltroChange}
              min={opcoes.periodo?.inicio || ''}
              max={opcoes.periodo?.fim || ''}
              style={CONTROL_STYLE}
            />
          </label>
          <label style={LABEL_STYLE}>
            Secretaria
            <select name="secretaria_id" value={filtros.secretaria_id} onChange={handleFiltroChange} style={CONTROL_STYLE}>
              <option value="">Todas</option>
              {opcoes.secretarias?.map((s) => (
                <option key={s.id} value={s.id}>{s.nome}</option>
              ))}
            </select>
          </label>
          <label style={LABEL_STYLE}>
            Setor
            <select name="setor_id" value={filtros.setor_id} onChange={handleFiltroChange} style={CONTROL_STYLE}>
              <option value="">Todos</option>
              {opcoes.setores?.map((s) => (
                <option key={s.id} value={s.id}>{s.nome}</option>
              ))}
            </select>
          </label>
          <label style={LABEL_STYLE}>
            Tipo
            <select name="tipo_id" value={filtros.tipo_id} onChange={handleFiltroChange} style={CONTROL_STYLE}>
              <option value="">Todos</option>
              {opcoes.tipos?.map((t) => (
                <option key={t.id} value={t.id}>{t.nome}</option>
              ))}
            </select>
          </label>
          <label style={LABEL_STYLE}>
            Status
            <select name="status" value={filtros.status} onChange={handleFiltroChange} style={CONTROL_STYLE}>
              <option value="">Todos</option>
              {opcoes.status?.map((st) => (
                <option key={st} value={st}>{st}</option>
              ))}
            </select>
          </label>
          <label style={LABEL_STYLE}>
            Bairro
            <select name="bairro" value={filtros.bairro} onChange={handleFiltroChange} style={CONTROL_STYLE}>
              <option value="">Todos</option>
              {opcoes.bairros?.map((b) => (
                <option key={b} value={b}>{b}</option>
              ))}
            </select>
          </label>
        </div>

        <div style={{ marginTop: 16, display: 'flex', gap: 8 }}>
          <button
            type="button"
            onClick={resetFiltros}
            style={{
              flex: 1,
              borderRadius: 10,
              border: '1px solid rgba(148, 163, 184, 0.6)',
              background: 'transparent',
              color: '#f8fafc',
              padding: '0.65rem 0.85rem',
              fontWeight: 600,
              cursor: 'pointer',
              transition: 'background 0.2s ease'
            }}
            onMouseEnter={(e) => e.currentTarget.style.background = 'rgba(148, 163, 184, 0.15)'}
            onMouseLeave={(e) => e.currentTarget.style.background = 'transparent'}
          >
            Limpar filtros
          </button>
          <button
            type="button"
            onClick={resetPanelPosition}
            style={{
              flex: 1,
              borderRadius: 10,
              border: 'none',
              background: 'linear-gradient(135deg, #38bdf8, #0ea5e9)',
              color: '#0f172a',
              padding: '0.65rem 0.85rem',
              fontWeight: 600,
              cursor: 'pointer',
              boxShadow: '0 10px 25px rgba(14, 165, 233, 0.45)'
            }}
          >
            Restaurar posição
          </button>
        </div>
      </div>
    </div>
  );
}
