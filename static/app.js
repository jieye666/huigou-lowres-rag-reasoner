/* Frontend logic for HuiGou Low-Resource RAG Reasoning System (offline-safe) */

let META = null;

function esc(str) {
  return String(str ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function formatBold(text) {
  return esc(text).replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>");
}

// Tab switching
document.querySelectorAll(".tab").forEach((btn) => {
  btn.addEventListener("click", () => {
    document.querySelectorAll(".tab").forEach((b) => b.classList.remove("active"));
    document.querySelectorAll(".panel").forEach((p) => p.classList.remove("active"));
    btn.classList.add("active");
    document.getElementById(`tab-${btn.dataset.tab}`).classList.add("active");
    if (btn.dataset.tab === "bench") {
      loadBenchmarks();
      loadHumanEval();
    }
  });
});

async function initMeta() {
  const res = await fetch("/api/meta");
  META = await res.json();

  const pills = document.getElementById("meta-pills");
  pills.innerHTML = `
    <span class="pill">商品库 ${META.catalog_stats.skus} SKU / ${META.catalog_stats.brands} 品牌</span>
    <span class="pill">知识图谱 ${META.kg_stats.num_nodes} 节点 / ${META.kg_stats.num_edges} 边</span>
    <span class="pill">对比编码器 ${META.encoder_params} 参数</span>
  `;

  // Tab 1 chips
  const chips = document.getElementById("swahili-chips");
  chips.innerHTML = META.sample_swahili
    .map(
      (s, i) =>
        `<button class="chip ${s.tag === "ood" || s.tag === "abstain" ? "chip-ood" : ""}" data-q="${esc(s.query)}">${esc(s.label)}</button>`
    )
    .join("");
  chips.querySelectorAll(".chip").forEach((c) => {
    c.addEventListener("click", () => {
      document.getElementById("rag-input").value = c.dataset.q;
      runLowResQuery();
    });
  });
  document.getElementById("rag-input").value = META.sample_swahili[0].query;

  // Tab 2 questions
  const sel = document.getElementById("kg-question-select");
  sel.innerHTML = META.sample_multihop
    .map(
      (q) =>
        `<option value="${esc(q.id)}">[${q.hops}跳] ${esc(q.question_zh)}</option>`
    )
    .join("");
  document.getElementById("kg-stats-tag").textContent =
    `${META.kg_stats.num_nodes} 节点 · ${META.kg_stats.num_edges} 边 · 已隔离 ${META.kg_stats.blocked_shortcut_edges} 条测试捷径边`;

  // Tab 3 cases
  const grid = document.getElementById("aftersales-cases");
  grid.innerHTML = META.aftersales_cases
    .map(
      (c, i) => `
      <button class="case-btn ${i === 3 ? "active" : ""}" data-oid="${esc(c.order_id)}">
        <strong>${esc(c.order_id)} · ${esc(c.label)}</strong>
        <span>${esc(c.description)}</span>
      </button>`
    )
    .join("");
  grid.querySelectorAll(".case-btn").forEach((b) => {
    b.addEventListener("click", () => {
      grid.querySelectorAll(".case-btn").forEach((x) => x.classList.remove("active"));
      b.classList.add("active");
      runArbitration(b.dataset.oid);
    });
  });

  // Pre-run default showcases so the UI feels alive immediately
  runLowResQuery();
  runKGSearch();
  runArbitration("ORD-20261001-007");
}

function statusBadge(status) {
  if (status === "VERIFIED") return ["核验通过 VERIFIED", "badge-ok"];
  if (status === "FIELD_FIXED") return ["已纠错 FIELD_FIXED", "badge-fix"];
  if (status === "RETRIED") return ["回查锁定 RETRIED", "badge-fix"];
  return ["选择性拒答 ABSTAINED", "badge-warn"];
}

async function runLowResQuery() {
  const query = document.getElementById("rag-input").value.trim();
  if (!query) return;
  const use_calibration = document.getElementById("opt-calibration").checked;
  const simulate_field_swap = document.getElementById("opt-field-swap").checked;
  const res = await fetch("/api/lowres/query", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ query, use_calibration, simulate_field_swap, top_k: 3 }),
  });
  const data = await res.json();
  if (!res.ok) {
    alert(data.error || "请求失败");
    return;
  }

  document.getElementById("rag-result").classList.remove("hidden");
  const [label, cls] = statusBadge(data.verification.status);
  const badge = document.getElementById("rag-status-badge");
  badge.textContent = label;
  badge.className = `badge ${cls}`;

  document.getElementById("rag-reply-text").innerHTML = formatBold(data.reply);
  document.getElementById("rag-latency").textContent = `端到端 ${data.latency_ms} ms`;
  document.getElementById("rag-parsed-meta").innerHTML = `
    <span class="kv-pill">品牌: <b>${esc(data.parsed.brand || "未识别")}</b></span>
    <span class="kv-pill">类目词: <b>${esc(data.parsed.phrase || "未识别")}</b></span>
    <span class="kv-pill">字段: <b>${esc(data.parsed.target_field_zh)}</b></span>
    <span class="kv-pill">N-gram覆盖: <b>${data.encoder_coverage.hit_grams}/${data.encoder_coverage.total_grams}</b></span>
    <span class="kv-pill">校准置信度: <b>${(data.calibration.confidence * 100).toFixed(1)}%</b></span>
  `;

  // Top-5 subcategory bar chart
  const topSc = data.calibration.top_subcategories;
  const maxVal = Math.max(
    0.01,
    ...topSc.map((s) => Math.abs(data.calibration.enabled ? s.calibrated_sim : s.raw_logit))
  );
  document.getElementById("rag-subcat-bars").innerHTML = topSc
    .map((s) => {
      const val = data.calibration.enabled ? s.calibrated_sim : s.raw_logit;
      const pct = Math.max(0, Math.min(100, (Math.max(0, val) / maxVal) * 100));
      const fill = pct >= 70 ? "fill-emerald" : "fill-blue";
      return `
        <div class="bar-row">
          <div class="bar-label">
            <span><strong>${esc(s.zh_name)}</strong> (${esc(s.subcategory)})</span>
            <span class="mono">${data.calibration.enabled ? `校准 ${s.calibrated_sim.toFixed(3)}` : `Logit ${s.raw_logit.toFixed(3)}`}</span>
          </div>
          <div class="bar-track"><div class="bar-fill ${fill}" style="width:${pct}%"></div></div>
        </div>`;
    })
    .join("");

  // Monolingual vs Reranked table
  const tbody = document.getElementById("rag-candidates-tbody");
  const rows = [];
  data.monolingual_candidates.forEach((c, i) => {
    rows.push(`<tr><td>单语初检 #${i + 1}</td><td class="mono">${esc(c.sku_id)}</td><td>${esc(c.title)}</td><td>${esc(c.subcategory_zh)}</td><td>¥${Number(c.price).toFixed(1)}</td><td>-</td></tr>`);
  });
  data.reranked_candidates.forEach((c, i) => {
    const isTop = i === 0 && !data.verification.abstained && c.sku_id === data.verification.verified_sku_id;
    rows.push(`<tr class="${isTop ? "highlight-row" : ""}"><td><strong>对比重排 #${i + 1}</strong></td><td class="mono">${esc(c.sku_id)}</td><td>${esc(c.title)}</td><td>${esc(c.subcategory_zh)}</td><td><strong>¥${Number(c.price).toFixed(1)}</strong></td><td class="mono">${Number(c.score).toFixed(3)}</td></tr>`);
  });
  tbody.innerHTML = rows.join("");

  // KG trace
  const chainBox = document.getElementById("rag-kg-chain");
  const kgMeta = document.getElementById("rag-kg-meta");
  if (data.kg_evidence_trace && data.kg_evidence_trace.evidence_chain.length > 0) {
    kgMeta.textContent = `A* 扩展 ${data.kg_evidence_trace.expansions} 节点 · ${data.kg_evidence_trace.latency_ms} ms`;
    chainBox.innerHTML = data.kg_evidence_trace.evidence_chain
      .map(
        (st) => `
        <div class="chain-step">
          <span class="mono muted">#${st.step}</span>
          <span class="node-chip">${esc(st.src_label)}</span>
          <span class="rel-arrow">— ${esc(st.relation)} →</span>
          <span class="node-chip">${esc(st.dst_label)}</span>
        </div>`
      )
      .join("");
  } else {
    kgMeta.textContent = "未触发事实报价";
    chainBox.innerHTML = `<div class="alert-warn">当前询价未通过唯一类目核验，系统已拒答并阻断无依据的证据链输出。</div>`;
  }
}

async function runKGSearch() {
  const question_id = document.getElementById("kg-question-select").value;
  const algorithm = document.getElementById("kg-algo-select").value;
  const fault_injection = document.getElementById("kg-fault-toggle").checked;
  const res = await fetch("/api/kg/search", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ question_id, algorithm, fault_injection, compare_all: true }),
  });
  const data = await res.json();
  if (!res.ok) return;

  document.getElementById("kg-result").classList.remove("hidden");
  const p = data.primary;
  document.getElementById("kg-primary-title").textContent = `${p.algorithm} 搜索轨迹（标准答案：${data.question.gold_value}）`;
  const badge = document.getElementById("kg-primary-badge");
  if (p.correct) {
    badge.textContent = `命中 · 扩展 ${p.expansions} 节点`;
    badge.className = "badge badge-ok";
  } else {
    badge.textContent = p.fault_injection ? "故障注入已拦截" : "预算内未命中";
    badge.className = "badge badge-warn";
  }

  const chainEl = document.getElementById("kg-primary-chain");
  if (p.evidence_chain && p.evidence_chain.length) {
    chainEl.innerHTML = p.evidence_chain
      .map(
        (st) => `
        <div class="chain-step">
          <span class="mono muted">#${st.step}</span>
          <span class="node-chip">${esc(st.src_label)}</span>
          <span class="rel-arrow">— ${esc(st.relation)} →</span>
          <span class="node-chip">${esc(st.dst_label)}</span>
        </div>`
      )
      .join("");
  } else {
    chainEl.innerHTML = `<div class="chain-step">${esc(p.answer_label)}（扩展 ${p.expansions} 节点，冗余 ${p.redundant}）</div>`;
  }

  const faultBox = document.getElementById("kg-fault-box");
  if (p.fault_injection && p.blocked_events && p.blocked_events.length) {
    faultBox.classList.remove("hidden");
    faultBox.innerHTML = `<strong>专家规则审计日志：</strong><br/>${p.blocked_events.map(esc).join("<br/>")}`;
  } else {
    faultBox.classList.add("hidden");
  }

  document.getElementById("kg-compare-tbody").innerHTML = data.comparisons
    .map(
      (c) => `
      <tr class="${c.id === algorithm ? "highlight-row" : ""}">
        <td><strong>${esc(c.algorithm)}</strong></td>
        <td>${c.correct ? '<span class="badge badge-ok">✓</span>' : '<span class="badge badge-err">✗</span>'}</td>
        <td>${c.hops || "-"}</td>
        <td class="mono">${c.expansions}</td>
        <td class="mono">${c.redundant}</td>
        <td class="mono">${c.latency_ms} ms</td>
      </tr>`
    )
    .join("");
}

async function runArbitration(order_id) {
  const res = await fetch("/api/aftersales/arbitrate", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ order_id }),
  });
  const d = await res.json();
  if (!res.ok) return;

  document.getElementById("aftersales-result").classList.remove("hidden");
  document.getElementById("as-verdict-title").textContent = `${d.order_id} · ${d.sku_title}`;
  const badge = document.getElementById("as-verdict-badge");
  badge.textContent = d.verdict_zh;
  badge.className = `badge ${
    d.verdict === "ELIGIBLE_RETURN"
      ? "badge-ok"
      : d.verdict === "SPECIAL_APPROVED"
      ? "badge-fix"
      : "badge-err"
  }`;

  document.getElementById("as-summary-kv").innerHTML = `
    <div class="kv-item"><b>签收时长</b>${d.signed_hours} h（7天阈值 168h）</div>
    <div class="kv-item"><b>支付时长</b>${d.paid_hours} h（价保阈值 360h）</div>
    <div class="kv-item"><b>实付 / 当前价</b>¥${d.price_paid.toFixed(2)} / ¥${d.current_price.toFixed(2)}</div>
    <div class="kv-item"><b>15天价保退差</b>${d.price_guarantee_eligible ? `符合（退 ¥${d.price_guarantee_refund.toFixed(2)}）` : "不符合"}</div>
    <div class="kv-item"><b>推理耗时 / 规则步数</b>${d.latency_ms} ms / ${d.rule_steps} 步</div>
    <div class="kv-item"><b>证据冲突因子 K</b>${d.ds_evidence.conflict_factor_k.toFixed(4)} ${d.ds_evidence.is_zadeh_extreme ? "（极端 Zadeh 冲突！）" : ""}</div>
  `;

  document.getElementById("as-proof-tree").innerHTML = d.proof_tree
    .map(
      (s) =>
        `<div class="proof-item">[${esc(s.rule_id)}] ${esc(s.premises.join(" ∧ "))} ⇒ <strong>${esc(s.conclusion)}</strong>（${esc(s.desc)}）</div>`
    )
    .join("");

  document.getElementById("as-conflict-badge").textContent = `K = ${d.ds_evidence.conflict_factor_k.toFixed(4)}`;

  const renderDS = (title, obj, colorMap) => `
    <div class="ds-block">
      <h4>${title}</h4>
      <div class="bar-list">
        ${[["B", "买家责任 B"], ["S", "商家责任 S"], ["L", "物流责任 L"]]
          .map(
            ([k, lbl]) => `
            <div class="bar-row">
              <div class="bar-label"><span>${lbl}</span><span class="mono">${(obj[k] * 100).toFixed(2)}%</span></div>
              <div class="bar-track"><div class="bar-fill ${colorMap[k]}" style="width:${(obj[k] * 100).toFixed(2)}%"></div></div>
            </div>`
          )
          .join("")}
      </div>
    </div>`;

  document.getElementById("as-ds-bars").innerHTML =
    renderDS("经典 Dempster 正交和" + (d.ds_evidence.is_zadeh_extreme ? "（发生 Zadeh 悖论！）" : ""), d.ds_evidence.classic_dempster, { B: "fill-red", S: "fill-amber", L: "fill-blue" }) +
    renderDS("Murphy 加权平均修正（本文方案）", d.ds_evidence.murphy_corrected, { B: "fill-emerald", S: "fill-indigo", L: "fill-blue" });

  const fz = document.getElementById("as-fuzzy-box");
  if (d.fuzzy_compensation) {
    fz.classList.remove("hidden");
    fz.innerHTML = `<strong>Mamdani 模糊柔性关怀券（离散重心法 N=200）：</strong> 微超期 <b>${d.fuzzy_compensation.overdue_hours} h</b>，买家信誉 <b>${d.fuzzy_compensation.buyer_credit}</b> 分 → 自动核发体验关怀券 <b>¥${d.fuzzy_compensation.voucher_rmb.toFixed(2)}</b>。`;
  } else {
    fz.classList.add("hidden");
  }
}

async function loadBenchmarks() {
  const res = await fetch("/api/benchmarks");
  if (!res.ok) return;
  const d = await res.json();
  const e23 = d.exp1_lowres_rag.encoder_23g;
  const kgS = d.exp3_multihop_kg.strategies;
  const gaA = kgS.find((x) => x.strategy.includes("遗传调参")) || kgS[0];
  const z = d.exp4_aftersales.zadeh_paradox;

  document.getElementById("bench-kpis").innerHTML = `
    <div class="kpi"><div class="label">低资源对比重排准确率</div><div class="val">${(e23.overall.rerank.acc * 100).toFixed(2)}%</div><div class="sub">单语基线 ${(e23.overall.mono.acc * 100).toFixed(2)}% → +${((e23.overall.rerank.acc - e23.overall.mono.acc) * 100).toFixed(2)}%</div></div>
    <div class="kpi"><div class="label">严格核验错报率</div><div class="val">${(e23.overall.rerank_verify.error_rate * 100).toFixed(2)}%</div><div class="sub">字段互换纠错 ${e23.field_swap_test.fixed}/${e23.field_swap_test.tested}</div></div>
    <div class="kpi"><div class="label">遗传 A* 平均扩展节点</div><div class="val">${gaA.avg_expansions}</div><div class="sub">BFS ${kgS[0].avg_expansions} → 冗余率 ${(gaA.redundant_ratio * 100).toFixed(1)}%</div></div>
    <div class="kpi"><div class="label">Zadeh 悖论买家误判</div><div class="val">${(z.murphy_corrected.B * 100).toFixed(2)}%</div><div class="sub">经典 Dempster 为 ${(z.classic_dempster.B * 100).toFixed(0)}%</div></div>
  `;

  const rowMap = [
    ["mono", "单语品牌初检基线"],
    ["rerank", "2+3-gram 对比重排（品牌约束）"],
    ["rerank_verify", "重排 + 严格核验（τ=0.65）"],
    ["rerank_verify_retry", "重排 + 核验 + 单次回查"],
  ];
  document.getElementById("bench-exp1-tbody").innerHTML = rowMap
    .map(([k, lbl]) => {
      const r = e23.overall[k];
      return `<tr><td>${lbl}</td><td>${r.ok}</td><td>${r.wrong}</td><td>${r.abstain}</td><td>${(r.acc * 100).toFixed(2)}%</td><td>${(r.error_rate * 100).toFixed(2)}%</td></tr>`;
    })
    .join("");

  document.getElementById("bench-exp3-tbody").innerHTML = kgS
    .map(
      (s) => `<tr><td>${esc(s.strategy)}</td><td>${(s.accuracy * 100).toFixed(2)}%</td><td class="mono">${s.avg_expansions}</td><td>${s.avg_success_hops}</td><td>${(s.redundant_ratio * 100).toFixed(2)}%</td></tr>`
    )
    .join("");
}

async function loadHumanEval() {
  const res = await fetch("/api/human-eval");
  if (!res.ok) return;
  const d = await res.json();
  const s = d.summary;
  document.getElementById("he-count-tag").textContent = `已录入 ${s.count} 条`;
  document.getElementById("he-overall").textContent = s.count > 0 ? `综合均分 ${s.avg_overall.toFixed(2)} / 5.00` : "暂无人工评分";

  const dims = [
    ["语义相关性", s.avg_relevance, "fill-blue"],
    ["证据可溯源性", s.avg_traceability, "fill-emerald"],
    ["表达清晰度", s.avg_fluency, "fill-indigo"],
    ["拒答/仲裁合理性", s.avg_safety, "fill-amber"],
  ];
  document.getElementById("he-bars").innerHTML = dims
    .map(
      ([lbl, v, cls]) => `
      <div class="bar-row">
        <div class="bar-label"><span>${lbl}</span><span class="mono">${v.toFixed(2)} / 5</span></div>
        <div class="bar-track"><div class="bar-fill ${cls}" style="width:${(v / 5) * 100}%"></div></div>
      </div>`
    )
    .join("");

  document.getElementById("he-tbody").innerHTML = d.records
    .slice(0, 8)
    .map(
      (r) => `<tr><td class="mono">${esc(r.created_at.slice(5, 16))}</td><td>${esc(r.annotator)}</td><td class="mono">${r.relevance}/${r.traceability}/${r.fluency}/${r.safety}</td><td>${esc(r.comment || "-")}</td></tr>`
    )
    .join("");
}

// Event bindings
document.getElementById("rag-submit").addEventListener("click", runLowResQuery);
document.getElementById("rag-input").addEventListener("keydown", (e) => {
  if (e.key === "Enter") runLowResQuery();
});
document.getElementById("opt-calibration").addEventListener("change", runLowResQuery);
document.getElementById("opt-field-swap").addEventListener("change", runLowResQuery);
document.getElementById("kg-run-btn").addEventListener("click", runKGSearch);

[["he-rel", "v-rel"], ["he-trc", "v-trc"], ["he-flu", "v-flu"], ["he-saf", "v-saf"]].forEach(([inp, out]) => {
  document.getElementById(inp).addEventListener("input", (e) => {
    document.getElementById(out).textContent = e.target.value;
  });
});

document.getElementById("he-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const payload = {
    annotator: document.getElementById("he-annotator").value,
    sample_query: document.getElementById("he-query").value,
    relevance: Number(document.getElementById("he-rel").value),
    traceability: Number(document.getElementById("he-trc").value),
    fluency: Number(document.getElementById("he-flu").value),
    safety: Number(document.getElementById("he-saf").value),
    comment: document.getElementById("he-comment").value,
  };
  const res = await fetch("/api/human-eval", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (res.ok) {
    document.getElementById("he-comment").value = "";
    loadHumanEval();
  }
});

initMeta();
