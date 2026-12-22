// Lightweight Lazy-Loaded Pickup Map Modal (Leaflet + CartoDB Positron Porcelain Tiles)

const LEAFLET_CSS = 'https://cdn.jsdelivr.net/npm/leaflet@1.9.4/dist/leaflet.css';
const LEAFLET_JS = 'https://cdn.jsdelivr.net/npm/leaflet@1.9.4/dist/leaflet.js';
const TILE_URL = 'https://tile.openstreetmap.org/{z}/{x}/{y}.png';

const esc = x =>
  String(x ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

let leafletPromise = null;
function loadLeaflet() {
  if (window.L) return Promise.resolve(window.L);
  if (leafletPromise) return leafletPromise;
  leafletPromise = new Promise((resolve, reject) => {
    if (!document.querySelector('link[data-leaflet-css]')) {
      const link = document.createElement('link');
      link.rel = 'stylesheet';
      link.href = LEAFLET_CSS;
      link.dataset.leafletCss = '1';
      document.head.appendChild(link);
    }
    const script = document.createElement('script');
    script.src = LEAFLET_JS;
    script.async = true;
    script.onload = () => (window.L ? resolve(window.L) : reject(new Error('Leaflet failed to initialize')));
    script.onerror = () => reject(new Error('지도 라이브러리를 불러오지 못했습니다.'));
    document.head.appendChild(script);
  });
  return leafletPromise;
}

function haversineKm(lat1, lng1, lat2, lng2) {
  const R = 6371;
  const toRad = d => (d * Math.PI) / 180;
  const dLat = toRad(lat2 - lat1);
  const dLng = toRad(lng2 - lng1);
  const a =
    Math.sin(dLat / 2) ** 2 +
    Math.cos(toRad(lat1)) * Math.cos(toRad(lat2)) * Math.sin(dLng / 2) ** 2;
  return R * 2 * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a));
}

function formatDist(km) {
  if (!Number.isFinite(km)) return '';
  if (km < 1) return Math.round(km * 1000) + 'm';
  return km.toFixed(1) + 'km';
}

function naverMapUrl(name, addr) {
  return 'https://map.naver.com/p/search/' + encodeURIComponent(addr || name);
}

function kakaoMapUrl(name, lat, lng) {
  if (Number.isFinite(lat) && Number.isFinite(lng)) {
    return `https://map.kakao.com/link/to/${encodeURIComponent(name)},${lat},${lng}`;
  }
  return 'https://map.kakao.com/link/search/' + encodeURIComponent(name);
}

/**
 * Resolve concrete pickup map pins for a product from its offers + live Bottle Bunker store stock.
 */
export function resolvePickupPins(w, offerRows, liveBunkerCodes = null) {
  const stores = window.STORES || {};
  const regions = window.REGION_COORDS || {};
  const pins = [];
  const seen = new Set();

  const addStorePin = (storeId, price, url, stockNote = '재고 있음', isApprox = false) => {
    const s = stores[storeId];
    if (!s || seen.has(storeId)) return;
    seen.add(storeId);
    pins.push({
      id: storeId,
      name: s.n,
      short: s.short || s.n,
      ch: s.ch,
      chLabel: s.chLabel || '',
      lat: s.lat,
      lng: s.lng,
      addr: s.addr || '',
      hours: s.hours || '',
      price: Number(price) || 0,
      url: url || s.url || '',
      stockNote,
      isApprox,
    });
  };

  for (const o of offerRows || []) {
    const [label, price, , st, url, src, storeIds] = o;
    // Future channels (Winenara, Homeplus, Kihya, etc.) can attach explicit storeIds array at o[6]
    if (Array.isArray(storeIds) && storeIds.length) {
      for (const sid of storeIds) addStorePin(sid, price, url, st === 'in' ? '재고 있음' : '재고 확인 필요');
      continue;
    }
    if (src === 'jamsil') {
      addStorePin('bb-2361', price, url, st === 'in' ? '재고 있음' : '재고 확인 필요');
      continue;
    }
    if (src === 'official' || src === 'bottlebunker' || src === 'liquor') {
      const codes =
        Array.isArray(liveBunkerCodes) && liveBunkerCodes.length
          ? liveBunkerCodes
          : ['2361', '2201', '2726'];
      const note = Array.isArray(liveBunkerCodes) ? '재고 있음' : '지점 확인 필요';
      for (const cd of codes) addStorePin('bb-' + cd, price, url, note);
      continue;
    }
    if (src === 'dailyshot-store' || (w.source === 'dailyshot' && w.pickupType === 'store')) {
      const m = String(label || '').match(/\(([^)]+)\)/);
      const reg = (m ? m[1] : w.storeRegion || '').trim();
      const coord = regions[reg] || regions[reg.split(/\s+/)[0]] || null;
      const key = 'ds-reg:' + (reg || 'kr');
      if (coord && !seen.has(key)) {
        seen.add(key);
        pins.push({
          id: key,
          name: reg ? `데일리샷 제휴 매장 (${reg})` : '데일리샷 제휴 매장',
          short: reg || '제휴 매장',
          ch: 'dailyshot',
          chLabel: '데일리샷',
          lat: coord[0],
          lng: coord[1],
          addr: reg ? `${reg} 인근 (정확한 매장 주소는 데일리샷에서 확인)` : '매장 주소는 데일리샷에서 확인',
          hours: '',
          price: Number(price) || 0,
          url: url || w.url || '',
          stockNote: '매장 방문 픽업',
          isApprox: true,
        });
      }
    }
  }

  return pins;
}

let activeMap = null;
let userLoc = null;

export async function openPickupMapModal(dlg, host, { wine, pins, money, onToast }) {
  if (!dlg || !host) return;
  const titleEl = document.getElementById('mapDialogTitle');
  if (titleEl) titleEl.textContent = `🗺️ 픽업 매장 지도 · ${wine?.name || ''}`;

  if (!pins || !pins.length) {
    host.innerHTML =
      '<div class="pm-empty"><strong>지도에 표시할 오프라인 매장 정보가 없어요</strong><p>전국 편의점 픽업 또는 택배 상품은 구매처 링크에서 가까운 수령 지점을 바로 고를 수 있습니다.</p></div>';
    if (!dlg.open) dlg.showModal();
    return;
  }

  host.innerHTML = `
    <div class="pm-toolbar">
      <span class="pm-summary">픽업 가능 매장 <strong>${pins.length}곳</strong></span>
      <button type="button" class="pm-loc-btn" id="pmLocBtn">📍 내 위치로 거리 보기</button>
    </div>
    <div class="pm-canvas-wrap">
      <div id="pmMapCanvas" class="pm-map-canvas" aria-label="픽업 매장 지도">
        <span class="pm-loading">지도를 불러오는 중…</span>
      </div>
    </div>
    <div id="pmStoreList" class="pm-store-list"></div>
  `;

  if (!dlg.open) dlg.showModal();

  let L;
  try {
    L = await loadLeaflet();
  } catch (err) {
    const canvas = host.querySelector('#pmMapCanvas');
    if (canvas) canvas.innerHTML = '<span class="pm-loading">지도를 불러오지 못했습니다. 아래 매장 목록에서 바로 길찾기를 이용하세요.</span>';
    renderStoreList(host, pins, money, null, null);
    return;
  }

  if (activeMap) {
    try { activeMap.remove(); } catch {}
    activeMap = null;
  }

  const canvas = host.querySelector('#pmMapCanvas');
  if (!canvas) return;
  canvas.innerHTML = '';

  const map = L.map(canvas, { zoomControl: true, attributionControl: true });
  activeMap = map;

  L.tileLayer(TILE_URL, {
    attribution: '&copy; OpenStreetMap contributors',
    maxZoom: 19,
  }).addTo(map);

  const markersById = new Map();
  let userMarker = null;
  let selectedId = pins[0]?.id || '';

  const renderMarkersAndList = () => {
    const sorted = pins
      .map(p => ({
        ...p,
        distKm: userLoc ? haversineKm(userLoc.lat, userLoc.lng, p.lat, p.lng) : null,
      }))
      .sort((a, b) => {
        if (a.distKm != null && b.distKm != null && a.distKm !== b.distKm) return a.distKm - b.distKm;
        return (a.price || Infinity) - (b.price || Infinity);
      });

    for (const m of markersById.values()) map.removeLayer(m);
    markersById.clear();

    const bounds = [];
    for (const p of sorted) {
      const priceText = p.price > 0 ? money(p.price) : p.short;
      const icon = L.divIcon({
        className: 'pm-pin-wrap',
        html: `<div class="pm-pin${p.id === selectedId ? ' is-active' : ''}${p.isApprox ? ' is-approx' : ''}"><b>${esc(priceText)}</b><span>${esc(p.short)}</span></div>`,
        iconSize: [0, 0],
        iconAnchor: [0, 0],
      });
      const marker = L.marker([p.lat, p.lng], { icon }).addTo(map);
      marker.on('click', () => {
        selectedId = p.id;
        renderMarkersAndList();
        map.panTo([p.lat, p.lng], { animate: true });
      });
      markersById.set(p.id, marker);
      bounds.push([p.lat, p.lng]);
    }

    if (userLoc) {
      if (userMarker) map.removeLayer(userMarker);
      userMarker = L.circleMarker([userLoc.lat, userLoc.lng], {
        radius: 7,
        color: '#ffffff',
        weight: 2.5,
        fillColor: '#2563eb',
        fillOpacity: 1,
      }).addTo(map);
      bounds.push([userLoc.lat, userLoc.lng]);
    }

    renderStoreList(host, sorted, money, selectedId, p => {
      selectedId = p.id;
      renderMarkersAndList();
      map.setView([p.lat, p.lng], Math.max(map.getZoom(), 14), { animate: true });
    });

    return bounds;
  };

  const focusWithUserLoc = () => {
    const sorted = pins
      .map(p => ({ ...p, distKm: userLoc ? haversineKm(userLoc.lat, userLoc.lng, p.lat, p.lng) : null }))
      .sort((a, b) => (a.distKm ?? Infinity) - (b.distKm ?? Infinity));
    if (sorted[0]) selectedId = sorted[0].id;
    const allBounds = renderMarkersAndList();
    if (userLoc && sorted[0]) {
      const pair = [[userLoc.lat, userLoc.lng], [sorted[0].lat, sorted[0].lng]];
      map.fitBounds(pair, { paddingTopLeft: [58, 62], paddingBottomRight: [58, 30], maxZoom: 14 });
    } else if (allBounds.length === 1) {
      map.setView(allBounds[0], 14);
    } else if (allBounds.length > 1) {
      map.fitBounds(allBounds, { paddingTopLeft: [54, 58], paddingBottomRight: [54, 24], maxZoom: 14 });
    }
  };

  const bounds = renderMarkersAndList();
  setTimeout(() => {
    map.invalidateSize();
    if (userLoc) {
      focusWithUserLoc();
    } else if (bounds.length === 1) {
      map.setView(bounds[0], 14);
    } else if (bounds.length > 1) {
      map.fitBounds(bounds, { paddingTopLeft: [54, 58], paddingBottomRight: [54, 24], maxZoom: 14 });
    }
  }, 60);

  const locBtn = host.querySelector('#pmLocBtn');
  const requestUserLocation = ({ silent = false } = {}) => {
    if (!navigator.geolocation) {
      if (!silent) onToast?.('이 브라우저에서는 위치 정보를 지원하지 않습니다.', { type: 'warn', duration: 2400 });
      return;
    }
    if (locBtn) {
      locBtn.disabled = true;
      locBtn.textContent = '📍 위치 확인 중…';
    }
    navigator.geolocation.getCurrentPosition(
      pos => {
        userLoc = { lat: pos.coords.latitude, lng: pos.coords.longitude };
        if (locBtn) {
          locBtn.disabled = false;
          locBtn.textContent = '📍 내 위치 기준';
        }
        if (activeMap === map) focusWithUserLoc();
      },
      () => {
        if (locBtn) {
          locBtn.disabled = false;
          locBtn.textContent = '📍 내 위치로 거리 보기';
        }
        if (!silent) {
          onToast?.('위치 권한을 허용하면 가까운 매장순으로 정렬할 수 있어요.', { type: 'info', duration: 2800 });
        }
      },
      { enableHighAccuracy: false, timeout: 5000, maximumAge: 180000 }
    );
  };

  if (locBtn) {
    if (userLoc) locBtn.textContent = '📍 내 위치 기준';
    locBtn.addEventListener('click', () => requestUserLocation({ silent: false }));
  }

  // Automatically request user location when opening the map (silent fallback if denied)
  if (!userLoc && navigator.geolocation) {
    requestUserLocation({ silent: true });
  }

  const onClose = () => {
    if (activeMap) {
      try { activeMap.remove(); } catch {}
      activeMap = null;
    }
    dlg.removeEventListener('close', onClose);
  };
  dlg.addEventListener('close', onClose);
}

function renderStoreList(host, sorted, money, selectedId, onFocus) {
  const listEl = host.querySelector('#pmStoreList');
  if (!listEl) return;
  listEl.innerHTML = sorted
    .map(p => {
      const distHtml = p.distKm != null ? `<span class="pm-dist">${esc(formatDist(p.distKm))}</span>` : '';
      const navUrl = naverMapUrl(p.name, p.isApprox ? p.short : p.addr);
      const kakaoUrl = kakaoMapUrl(p.name, p.lat, p.lng);
      return `
        <div class="pm-store-card${p.id === selectedId ? ' is-active' : ''}" data-pm-focus="${esc(p.id)}">
          <div class="pm-sc-top">
            <div class="pm-sc-name">
              <strong>${esc(p.name)}</strong>
              <span class="pm-sc-status${p.isApprox ? ' is-approx' : ''}">${esc(p.stockNote)}</span>
              ${distHtml}
            </div>
            <strong class="pm-sc-price">${p.price > 0 ? money(p.price) : ''}</strong>
          </div>
          ${p.addr ? `<p class="pm-sc-addr">${esc(p.addr)}</p>` : ''}
          ${p.hours ? `<p class="pm-sc-hours">${esc(p.hours)}</p>` : ''}
          <div class="pm-sc-actions">
            <a class="pm-act-link" href="${esc(navUrl)}" target="_blank" rel="noopener">네이버지도 ↗</a>
            <a class="pm-act-link" href="${esc(kakaoUrl)}" target="_blank" rel="noopener">카카오맵 ↗</a>
            ${p.url ? `<a class="pm-act-link is-primary" href="${esc(p.url)}" target="_blank" rel="noopener">상품 페이지 ↗</a>` : ''}
          </div>
        </div>
      `;
    })
    .join('');

  if (onFocus) {
    listEl.onclick = e => {
      if (e.target.closest('a')) return;
      const card = e.target.closest('[data-pm-focus]');
      if (!card) return;
      const found = sorted.find(x => x.id === card.dataset.pmFocus);
      if (found) onFocus(found);
    };
  }
}
