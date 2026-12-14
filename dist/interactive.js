// CellarNote Soft Porcelain Interactive Layer (Production)
// Features:
//   1. Multi-Aroma Pastel Glow + Pointer Porcelain Sheen + 5/6-Axis Light Glass Radar
//   2. Clickable Aroma Tag Drill-down (click any aroma chip -> instant filter)
//   3. Gallery <-> Compact Index List Density Switcher
//   4. Quick Budget Range Chips with live item counts (cached & synced with #budget)
//   5. Quick Memory Peek popover on "내 기록" badge (uses live user notes)
//   6. Sliding segmented tab indicator, '/' search focus & live highlight, active filter chips,
//      stagger entrance, tactile wish/compare spring + sidebar pulse, detail ←/→ keyboard nav.

(function initSoftPorcelainInteractive() {
  const VIEW_MODE_KEY = 'cellarnote-view-mode-v1';

  function escapeHtml(s) {
    return String(s ?? '').replace(/[&<>"']/g, c => ({
      '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
    }[c]));
  }

  function escapeRegExp(s) {
    return s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
  }

  function highlightElementText(el, tokens) {
    if (!el) return;
    if (!el.dataset.spRawText) {
      el.dataset.spRawText = el.textContent || '';
    }
    const raw = el.dataset.spRawText;
    if (!tokens.length) {
      if (el.innerHTML !== raw) el.textContent = raw;
      return;
    }
    const pattern = new RegExp('(' + tokens.map(escapeRegExp).join('|') + ')', 'gi');
    const parts = raw.split(pattern);
    if (parts.length <= 1) {
      el.textContent = raw;
      return;
    }
    const frag = document.createDocumentFragment();
    parts.forEach((part, idx) => {
      if (!part) return;
      if (idx % 2 === 1) {
        const mark = document.createElement('mark');
        mark.className = 'sp-hl';
        mark.textContent = part;
        frag.appendChild(mark);
      } else {
        frag.appendChild(document.createTextNode(part));
      }
    });
    el.textContent = '';
    el.appendChild(frag);
  }

  function getLatestNoteForId(itemId) {
    const entries =
      window.__CELLAR_GET_NOTES__?.() ||
      window.__MOCK_CELLAR__?.getEntries?.() ||
      [];
    if (!entries.length) return null;
    let latest = null;
    let latestKey = '';
    const target = String(itemId);
    for (let i = 0; i < entries.length; i++) {
      const e = entries[i];
      if (String(e.wine) !== target) continue;
      const k = String(e.updatedAt || e.date || '');
      if (!latest || k >= latestKey) {
        latest = e;
        latestKey = k;
      }
    }
    return latest;
  }

  const budgetCountCache = new Map();
  function computeBudgetCounts() {
    const stockVal = document.getElementById('stock')?.value ?? 'in';
    if (budgetCountCache.has(stockVal)) return budgetCountCache.get(stockVal);

    const catalogs = [window.CATALOG || [], window.LIQUOR_CATALOG || [], window.DAILYSHOT_CATALOG || []];
    const prices = window.PRICES || {};
    const offers = window.OFFERS || {};
    const stock = window.STOCK || {};
    const counts = { '': 0, '0-20000': 0, '20000-30000': 0, '30000-50000': 0, '50000-100000': 0, '100000-': 0 };

    for (let c = 0; c < catalogs.length; c++) {
      const arr = catalogs[c];
      for (let i = 0; i < arr.length; i++) {
        const item = arr[i];
        if (item.source === 'jamsil') continue;
        const itemOffers = offers[item.id];
        const st = item.source === 'dailyshot'
          ? 'in'
          : (stock[item.id]?.[0] === 'in' || itemOffers?.some(o => o[3] === 'in') ? 'in' : (stock[item.id]?.[0] || 'unknown'));
        if (stockVal === 'in' && st !== 'in') continue;
        if (stockVal === 'out' && st !== 'out') continue;
        if (stockVal === 'unknown' && st !== 'unknown') continue;

        const pEntry = prices[item.id];
        const price = Number((itemOffers?.[0]?.[1] > 0 ? itemOffers[0][1] : (pEntry && pEntry[0] > 0 ? pEntry[0] : item.price)) || 0);
        counts['']++;
        if (price > 0 && price <= 20000) counts['0-20000']++;
        else if (price > 20000 && price <= 30000) counts['20000-30000']++;
        else if (price > 30000 && price <= 50000) counts['30000-50000']++;
        else if (price > 50000 && price <= 100000) counts['50000-100000']++;
        else if (price > 100000) counts['100000-']++;
      }
    }
    budgetCountCache.set(stockVal, counts);
    return counts;
  }

  function mount() {
    const header = document.querySelector('header');
    const sourceTabs = document.getElementById('sourceTabs');
    const filtersEl = document.querySelector('.filters');
    const searchInput = document.getElementById('search');
    const typeSelect = document.getElementById('type');
    const stockSelect = document.getElementById('stock');
    const budgetSelect = document.getElementById('budget');
    const sortSelect = document.getElementById('sort');
    const saleBtn = document.getElementById('saleOnly');
    const listControls = document.querySelector('.list-controls');
    const grid = document.getElementById('grid');
    const detailDialog = document.getElementById('detail');

    const dispatchInput = el => {
      if (!el) return;
      el.dispatchEvent(new Event('input', { bubbles: true }));
      el.dispatchEvent(new Event('change', { bubbles: true }));
    };

    // 0. Subtle header elevation on scroll
    const onScroll = () => {
      header?.classList.toggle('sp-scrolled', window.scrollY > 8);
    };
    window.addEventListener('scroll', onScroll, { passive: true });
    onScroll();

    // 1. Sliding Tab Indicator (#sourceTabs)
    let tabSlider = null;
    const syncTabSlider = () => {
      if (!sourceTabs || !tabSlider) return;
      const active = sourceTabs.querySelector('button.active');
      if (!active || active.offsetWidth === 0) {
        tabSlider.style.opacity = '0';
        return;
      }
      tabSlider.style.opacity = '1';
      tabSlider.style.width = `${active.offsetWidth}px`;
      tabSlider.style.transform = `translateX(${active.offsetLeft}px)`;
    };

    if (sourceTabs) {
      tabSlider = document.createElement('div');
      tabSlider.className = 'sp-tab-slider';
      tabSlider.setAttribute('aria-hidden', 'true');
      sourceTabs.prepend(tabSlider);

      const tabObserver = new MutationObserver(() => requestAnimationFrame(syncTabSlider));
      tabObserver.observe(sourceTabs, { attributes: true, subtree: true, attributeFilter: ['class', 'hidden'] });
      window.addEventListener('resize', syncTabSlider);
      requestAnimationFrame(syncTabSlider);
    }

    // 2. Expandable Search, '/' Shortcut & Clear (×) Button
    let searchClearBtn = null;
    const syncSearchState = () => {
      if (!filtersEl || !searchInput) return;
      const hasQuery = searchInput.value.trim().length > 0;
      filtersEl.classList.toggle('has-query', hasQuery);
      if (searchClearBtn) searchClearBtn.hidden = !hasQuery;
    };
    if (searchInput) {
      const searchWrap = document.getElementById('searchWrap');
      if (searchWrap) {
        searchClearBtn = document.createElement('button');
        searchClearBtn.type = 'button';
        searchClearBtn.className = 'sp-search-clear';
        searchClearBtn.setAttribute('aria-label', '검색어 지우기');
        searchClearBtn.title = '검색어 지우기 (Esc)';
        searchClearBtn.textContent = '×';
        searchClearBtn.hidden = true;
        searchClearBtn.addEventListener('click', () => {
          searchInput.value = '';
          dispatchInput(searchInput);
          syncSearchState();
          searchInput.focus();
        });
        searchWrap.appendChild(searchClearBtn);
      }
      searchInput.addEventListener('focus', () => filtersEl?.classList.add('is-searching'));
      searchInput.addEventListener('blur', () => {
        filtersEl?.classList.remove('is-searching');
        syncSearchState();
      });
      searchInput.addEventListener('input', syncSearchState);
      syncSearchState();
    }

    // 3. Target-Price Neighborhood Slider (±30%, min ±5,000 KRW)
    const PRICE_STEPS = [
      { target: 0,      label: '전체',   range: '',              desc: '' },
      { target: 10000,  label: '1만',    range: '5000-15000',    desc: '0.5~1.5만' },
      { target: 15000,  label: '1.5만',  range: '10000-20000',   desc: '1~2만' },
      { target: 20000,  label: '2만',    range: '14000-26000',   desc: '1.4~2.6만' },
      { target: 25000,  label: '2.5만',  range: '17500-32500',   desc: '1.7~3.2만' },
      { target: 30000,  label: '3만',    range: '21000-39000',   desc: '2.1~3.9만' },
      { target: 40000,  label: '4만',    range: '28000-52000',   desc: '2.8~5.2만' },
      { target: 50000,  label: '5만',    range: '35000-65000',   desc: '3.5~6.5만' },
      { target: 60000,  label: '6만',    range: '42000-78000',   desc: '4.2~7.8만' },
      { target: 70000,  label: '7만',    range: '49000-91000',   desc: '4.9~9.1만' },
      { target: 80000,  label: '8만',    range: '56000-104000',  desc: '5.6~10.4만' },
      { target: 100000, label: '10만',   range: '70000-130000',  desc: '7~13만' },
      { target: 120000, label: '12만',   range: '84000-156000',  desc: '8.4~15.6만' },
      { target: 150000, label: '15만',   range: '105000-195000', desc: '10.5~19.5만' },
      { target: 200000, label: '20만',   range: '140000-260000', desc: '14~26만' },
      { target: 300000, label: '30만',   range: '210000-390000', desc: '21~39만' },
      { target: 500000, label: '50만+',  range: '350000-',       desc: '35만+' },
    ];

    const budgetBar = document.createElement('div');
    budgetBar.className = 'sp-price-slider-bar';
    budgetBar.setAttribute('aria-label', '오늘의 예산 선택');
    budgetBar.innerHTML = `
      <span class="sp-ps-title">오늘의 예산</span>
      <button type="button" class="sp-ps-all is-active" aria-pressed="true">전체</button>
      <div class="sp-ps-track-wrap">
        <input type="range" class="sp-ps-range" min="0" max="${PRICE_STEPS.length - 1}" step="1" value="0" aria-label="오늘의 예산 선택">
        <div class="sp-ps-ticks" aria-hidden="true">
          <span>전체</span><span>2만</span><span>4만</span><span>7만</span><span>12만</span><span>50만+</span>
        </div>
      </div>
      <div class="sp-ps-readout">
        <strong class="sp-ps-val">편하게 둘러보기</strong>
      </div>
    `;

    const psRange = budgetBar.querySelector('.sp-ps-range');
    const psAllBtn = budgetBar.querySelector('.sp-ps-all');
    const psValEl = budgetBar.querySelector('.sp-ps-val');
    let sliderTimer = 0;

    const setBudgetValue = (rangeVal, labelText) => {
      if (!budgetSelect) return;
      if (rangeVal && ![...budgetSelect.options].some(o => o.value === rangeVal)) {
        const opt = document.createElement('option');
        opt.value = rangeVal;
        opt.textContent = labelText;
        budgetSelect.appendChild(opt);
      }
      budgetSelect.value = rangeVal;
      dispatchInput(budgetSelect);
    };

    const syncSliderVisual = idx => {
      const i = Math.max(0, Math.min(PRICE_STEPS.length - 1, Number(idx) || 0));
      const step = PRICE_STEPS[i];
      const pct = (i / (PRICE_STEPS.length - 1)) * 100;
      psRange.value = String(i);
      psRange.style.setProperty('--pct', `${pct}%`);
      const isAll = i === 0;
      psAllBtn.classList.toggle('is-active', isAll);
      psAllBtn.setAttribute('aria-pressed', isAll ? 'true' : 'false');
      budgetBar.classList.toggle('is-active', !isAll);
      if (isAll) {
        psValEl.textContent = '편하게 둘러보기';
      } else if (step.target >= 500000) {
        psValEl.textContent = '50만 원대+';
      } else {
        psValEl.textContent = `${step.label} 원대`;
      }
    };

    const renderBudgetBar = () => {
      const cur = budgetSelect?.value || '';
      const found = PRICE_STEPS.findIndex(s => s.range === cur);
      syncSliderVisual(found >= 0 ? found : 0);
    };

    psRange.addEventListener('input', () => {
      const idx = Number(psRange.value) || 0;
      syncSliderVisual(idx);
      if (sliderTimer) clearTimeout(sliderTimer);
      sliderTimer = setTimeout(() => {
        const step = PRICE_STEPS[idx];
        const lbl = idx === 0 ? '' : (step.target >= 500000 ? '50만 원대+' : `${step.label} 원대`);
        setBudgetValue(step.range, lbl);
      }, 45);
    });

    psAllBtn.addEventListener('click', () => {
      syncSliderVisual(0);
      setBudgetValue('', '');
    });

    // Restructure .filters into clean 2-row responsive toolbar:
    // Row 1: [Search Bar] + [Target Price Slider]
    // Row 2: [Type] [Stock] [Sort] [Sale Only] [Flavor Detail Search]
    if (filtersEl) {
      const searchWrap = document.getElementById('searchWrap');
      const rowPrimary = document.createElement('div');
      rowPrimary.className = 'sp-filter-row-primary';
      if (searchWrap) rowPrimary.appendChild(searchWrap);
      rowPrimary.appendChild(budgetBar);

      const rowSecondary = document.createElement('div');
      rowSecondary.className = 'sp-filter-row-secondary';
      [typeSelect, stockSelect, budgetSelect, sortSelect, saleBtn, document.getElementById('flavorFilterBtn')].forEach(el => {
        if (el) rowSecondary.appendChild(el);
      });

      filtersEl.classList.add('sp-filters-2row');
      filtersEl.appendChild(rowPrimary);
      filtersEl.appendChild(rowSecondary);
      renderBudgetBar();
    }

    // 4. Active Filter Pills Bar
    const filterBar = document.createElement('div');
    filterBar.className = 'sp-active-filters';
    filterBar.hidden = true;
    filterBar.setAttribute('aria-label', '적용된 필터');
    if (filtersEl && filtersEl.parentNode) {
      filtersEl.parentNode.insertBefore(filterBar, filtersEl.nextSibling);
    }

    const renderActiveFilters = () => {
      const chips = [];
      const q = searchInput?.value.trim() || '';
      if (q) {
        chips.push({
          label: '검색',
          value: q,
          clear: () => { searchInput.value = ''; dispatchInput(searchInput, 'input'); syncSearchState(); },
        });
      }
      if (typeSelect && typeSelect.value) {
        const text = typeSelect.options[typeSelect.selectedIndex]?.text || typeSelect.value;
        chips.push({
          label: '종류',
          value: text,
          clear: () => { typeSelect.value = ''; dispatchInput(typeSelect); },
        });
      }
      if (stockSelect && stockSelect.value !== 'in') {
        const text = stockSelect.options[stockSelect.selectedIndex]?.text || stockSelect.value;
        chips.push({
          label: '재고',
          value: text,
          clear: () => { stockSelect.value = 'in'; dispatchInput(stockSelect); },
        });
      }
      if (budgetSelect && budgetSelect.value) {
        const text = budgetSelect.options[budgetSelect.selectedIndex]?.text || budgetSelect.value;
        chips.push({
          label: '오늘의 예산',
          value: text,
          clear: () => { budgetSelect.value = ''; dispatchInput(budgetSelect); },
        });
      }
      if (sortSelect && sortSelect.value !== 'recommend' && sortSelect.value !== 'relevance') {
        const text = sortSelect.options[sortSelect.selectedIndex]?.text || sortSelect.value;
        chips.push({
          label: '정렬',
          value: text,
          clear: () => { sortSelect.value = 'recommend'; dispatchInput(sortSelect); },
        });
      }
      if (saleBtn && saleBtn.getAttribute('aria-pressed') === 'true') {
        chips.push({
          label: '할인',
          value: '지금 할인 중',
          clear: () => saleBtn.click(),
        });
      }

      if (!chips.length) {
        filterBar.hidden = true;
        filterBar.innerHTML = '';
        return;
      }

      filterBar.hidden = false;
      filterBar.innerHTML = '';
      chips.forEach(c => {
        const btn = document.createElement('button');
        btn.type = 'button';
        btn.className = 'sp-filter-chip';
        btn.innerHTML = `<span>${escapeHtml(c.label)}</span> <b>${escapeHtml(c.value)}</b> <span class="sp-x" aria-hidden="true">×</span>`;
        btn.addEventListener('click', c.clear);
        filterBar.appendChild(btn);
      });

      if (chips.length >= 2) {
        const clearAll = document.createElement('button');
        clearAll.type = 'button';
        clearAll.className = 'sp-filter-clear';
        clearAll.textContent = '전체 초기화';
        clearAll.addEventListener('click', () => chips.forEach(c => c.clear()));
        filterBar.appendChild(clearAll);
      }
    };

    const onFilterChange = () => {
      renderActiveFilters();
      renderBudgetBar();
    };
    [typeSelect, stockSelect, budgetSelect, sortSelect].forEach(el => el?.addEventListener('change', onFilterChange));
    searchInput?.addEventListener('input', renderActiveFilters);
    saleBtn?.addEventListener('click', () => setTimeout(renderActiveFilters, 20));
    renderActiveFilters();

    // 5. Gallery <-> Compact Index List Density Switcher
    let viewToggle = null;
    const applyViewMode = mode => {
      const isList = mode === 'list';
      grid?.classList.toggle('sp-list-view', isList);
      try { window.localStorage.setItem(VIEW_MODE_KEY, isList ? 'list' : 'gallery'); } catch {}
      viewToggle?.querySelectorAll('.sp-view-btn').forEach(btn => {
        const active = btn.dataset.view === (isList ? 'list' : 'gallery');
        btn.classList.toggle('is-active', active);
        btn.setAttribute('aria-pressed', active ? 'true' : 'false');
      });
    };

    if (listControls) {
      viewToggle = document.createElement('div');
      viewToggle.className = 'sp-view-toggle';
      viewToggle.setAttribute('role', 'group');
      viewToggle.setAttribute('aria-label', '보기 방식');
      viewToggle.innerHTML = `
        <button type="button" class="sp-view-btn is-active" data-view="gallery" aria-pressed="true" title="갤러리 카드 보기">⊞ 갤러리</button>
        <button type="button" class="sp-view-btn" data-view="list" aria-pressed="false" title="컴팩트 리스트 보기">≡ 리스트</button>
      `;
      viewToggle.querySelectorAll('.sp-view-btn').forEach(btn => {
        btn.addEventListener('click', () => applyViewMode(btn.dataset.view));
      });
      listControls.prepend(viewToggle);

      let savedView = 'gallery';
      try { savedView = window.localStorage.getItem(VIEW_MODE_KEY) || 'gallery'; } catch {}
      applyViewMode(savedView);
    }

    // 6. Card Enhancements: Multi-Aroma Pastel Glow, Memory Peek, Stagger, Highlight
    let gridFrame = 0;
    const enhanceGrid = () => {
      if (!grid) return;
      const cards = [...grid.querySelectorAll('.card')];
      const q = (searchInput?.value || '').trim();
      const tokens = q ? q.split(/\s+/).filter(t => t.length >= 1) : [];

      cards.forEach((card, i) => {
        const itemId = card.querySelector('[data-wish-toggle]')?.dataset.wishToggle || '';

        if (!card.dataset.spGlow) {
          const dots = [...card.querySelectorAll('.card-aroma-chip i')];
          const c1 = dots[0] ? getComputedStyle(dots[0]).backgroundColor : '';
          const c2 = dots[1] ? getComputedStyle(dots[1]).backgroundColor : c1;
          card.style.setProperty('--aroma-1', c1 || '#cbd5e1');
          card.style.setProperty('--aroma-2', c2 || c1 || '#e2e8f0');
          card.dataset.spGlow = '1';
        }

        card.querySelectorAll('.card-aroma-chip').forEach(chip => {
          if (!chip.title) chip.title = '클릭해서 이 향으로 바로 검색';
        });

        const myNoteBadge = card.querySelector('.card-my-note');
        if (myNoteBadge && !myNoteBadge.querySelector('.sp-memory-pop')) {
          const note = getLatestNoteForId(itemId);
          if (note) {
            const pop = document.createElement('div');
            pop.className = 'sp-memory-pop';
            pop.innerHTML = `
              <div class="sp-memory-head">
                <span class="sp-memory-stars">★ ${escapeHtml(note.stars || '-')}</span>
                <span class="sp-memory-date">${escapeHtml(note.date || '')}</span>
              </div>
              <p class="sp-memory-memo">${escapeHtml(note.memo || note.aromas || '기록된 메모가 없습니다.')}</p>
            `;
            myNoteBadge.appendChild(pop);
          }
        }

        if (!card.dataset.spAnimated) {
          card.dataset.spAnimated = '1';
          card.style.setProperty('--stagger', String(Math.min(i, 15)));
          card.classList.add('sp-enter');
        }

        highlightElementText(card.querySelector('.body b'), tokens);
        highlightElementText(card.querySelector('.body > small'), tokens);
      });
    };

    const scheduleEnhance = () => {
      if (gridFrame) cancelAnimationFrame(gridFrame);
      gridFrame = requestAnimationFrame(() => {
        gridFrame = 0;
        enhanceGrid();
        renderActiveFilters();
      });
    };

    if (grid) {
      const gridObserver = new MutationObserver(scheduleEnhance);
      gridObserver.observe(grid, { childList: true });
      enhanceGrid();

      grid.addEventListener('pointermove', e => {
        const photo = e.target.closest?.('.card .photo');
        if (!photo) return;
        const rect = photo.getBoundingClientRect();
        photo.style.setProperty('--mx', `${Math.round(e.clientX - rect.left)}px`);
        photo.style.setProperty('--my', `${Math.round(e.clientY - rect.top)}px`);
      }, { passive: true });
    }

    // 7. Click Handling: Aroma Tag Drill-down + Wish/Compare Spring + Card Index
    let activeCardIndex = -1;
    const pulseSidebarWish = () => {
      const wishItem = document.querySelector('#sidebar .sb-item[data-cat="wishlist"]') || [...document.querySelectorAll('#sidebar .sb-item')].find(el =>
        (el.textContent || '').includes('마셔보고 싶은') || (el.textContent || '').includes('찜한 술')
      );
      if (!wishItem) return;
      wishItem.classList.remove('sp-pulse');
      void wishItem.offsetWidth;
      wishItem.classList.add('sp-pulse');
      setTimeout(() => wishItem.classList.remove('sp-pulse'), 520);
    };

    grid?.addEventListener('click', e => {
      const aromaChip = e.target.closest('.card-aroma-chip');
      if (aromaChip && searchInput) {
        e.preventDefault();
        e.stopPropagation();
        const aroma = (aromaChip.textContent || '').trim();
        if (aroma) {
          searchInput.value = aroma;
          dispatchInput(searchInput, 'input');
          syncSearchState();
          renderActiveFilters();
          window.scrollTo({ top: 0, behavior: 'smooth' });
        }
        return;
      }

      const wishBtn = e.target.closest('.card-wish-btn');
      if (wishBtn) {
        wishBtn.classList.remove('sp-pop');
        void wishBtn.offsetWidth;
        wishBtn.classList.add('sp-pop');
        setTimeout(pulseSidebarWish, 30);
        return;
      }

      const cmpBtn = e.target.closest('.card-cmp-btn');
      if (cmpBtn) {
        cmpBtn.classList.remove('sp-pop');
        void cmpBtn.offsetWidth;
        cmpBtn.classList.add('sp-pop');
        return;
      }

      const card = e.target.closest('.card');
      if (card && grid) {
        const cards = [...grid.querySelectorAll('.card')];
        activeCardIndex = cards.indexOf(card);
        setTimeout(syncDetailNav, 30);
      }
    }, true);

    // 8. Detail Modal Continuous Prev / Next Navigation (← / →)
    let detailNav = null;
    let prevBtn = null;
    let nextBtn = null;
    let posLabel = null;

    const getCards = () => (grid ? [...grid.querySelectorAll('.card')] : []);

    const syncDetailNav = () => {
      if (!detailNav) return;
      const cards = getCards();
      if (!cards.length || activeCardIndex < 0 || activeCardIndex >= cards.length) {
        detailNav.hidden = true;
        return;
      }
      detailNav.hidden = false;
      posLabel.textContent = `${activeCardIndex + 1} / ${cards.length}`;
      prevBtn.disabled = activeCardIndex <= 0;
      nextBtn.disabled = activeCardIndex >= cards.length - 1;
    };

    const stepDetail = delta => {
      const cards = getCards();
      if (!cards.length) return;
      const nextIdx = activeCardIndex + delta;
      if (nextIdx < 0 || nextIdx >= cards.length) return;
      activeCardIndex = nextIdx;
      cards[nextIdx].click();
      syncDetailNav();
    };

    if (detailDialog) {
      const head = detailDialog.querySelector('.detail-dialog-head');
      const closeBtn = head?.querySelector('.close');
      if (head && closeBtn) {
        detailNav = document.createElement('div');
        detailNav.className = 'sp-detail-nav';
        detailNav.hidden = true;
        detailNav.innerHTML = `
          <button type="button" class="sp-nav-prev" title="이전 술 (←)">← 이전</button>
          <span class="sp-detail-pos">1 / 1</span>
          <button type="button" class="sp-nav-next" title="다음 술 (→)">다음 →</button>
        `;
        head.insertBefore(detailNav, closeBtn);
        prevBtn = detailNav.querySelector('.sp-nav-prev');
        nextBtn = detailNav.querySelector('.sp-nav-next');
        posLabel = detailNav.querySelector('.sp-detail-pos');
        prevBtn.addEventListener('click', () => stepDetail(-1));
        nextBtn.addEventListener('click', () => stepDetail(1));
      }
    }

    // Global Keyboard Navigation ('/', 'Escape', 'ArrowLeft', 'ArrowRight')
    window.addEventListener('keydown', e => {
      const tag = (e.target?.tagName || '').toLowerCase();
      const inInput = tag === 'input' || tag === 'textarea' || tag === 'select' || e.target?.isContentEditable;

      if (e.key === '/' && !inInput && !document.querySelector('dialog[open]')) {
        e.preventDefault();
        searchInput?.focus();
        searchInput?.select();
        return;
      }

      if (e.key === 'Escape' && document.activeElement === searchInput) {
        if (searchInput.value) {
          searchInput.value = '';
          dispatchInput(searchInput, 'input');
          syncSearchState();
        } else {
          searchInput.blur();
        }
        return;
      }

      if (detailDialog?.open && !inInput) {
        if (e.key === 'ArrowLeft') {
          e.preventDefault();
          stepDetail(-1);
        } else if (e.key === 'ArrowRight') {
          e.preventDefault();
          stepDetail(1);
        }
      }
    });
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', mount, { once: true });
  } else {
    mount();
  }
})();
