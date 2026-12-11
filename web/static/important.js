(() => {
  const $ = (s) => document.querySelector(s);
  const csrf = () => {
    const row = document.cookie.split("; ").find((x) => x.startsWith("zlr_csrf="));
    return row ? decodeURIComponent(row.split("=")[1] || "") : "";
  };
  const toast = (msg) => {
    const el = $("#toast");
    el.textContent = msg;
    el.classList.add("show");
    setTimeout(() => el.classList.remove("show"), 1800);
  };
  const fmt = (iso) => {
    if (!iso) return "—";
    const d = new Date(iso);
    return Number.isNaN(d.getTime()) ? "—" : new Intl.DateTimeFormat("zh-CN", {
      month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit",
    }).format(d);
  };
  const api = async (url, opts = {}) => {
    const r = await fetch(url, {
      credentials: "same-origin",
      headers: { "Content-Type": "application/json", "X-CSRF-Token": csrf(), ...(opts.headers || {}) },
      ...opts,
    });
    if (r.status === 401) { location.replace("/login"); throw new Error("unauthorized"); }
    if (!r.ok) throw new Error(String(r.status));
    return r.status === 204 ? {} : r.json();
  };

  const render = (events) => {
    const list = $("#list");
    list.replaceChildren();
    if (!events.length) {
      const empty = document.createElement("div");
      empty.className = "empty";
      empty.textContent = "还没有高重要度记录。等对方说一句有明显情感指向的话，系统会自动记在这里。";
      list.append(empty);
      return;
    }
    events.forEach((e) => {
      const card = document.createElement("article");
      card.className = "card" + (e.favorite ? " fav" : "");
      const meta = document.createElement("div");
      meta.className = "meta";
      const left = document.createElement("span");
      left.textContent = `${fmt(e.created_at)} · ${e.source || "桌面窗口"}`;
      const right = document.createElement("span");
      right.textContent = e.favorite ? "已收藏" : "";
      meta.append(left, right);

      const quote = document.createElement("blockquote");
      quote.textContent = e.incoming || "（没有记录原话）";
      const reply = document.createElement("p");
      reply.className = "reply";
      reply.textContent = e.reply ? `当时的建议：${e.reply}` : "这条需要你自己处理，系统没有自动回复。";
      card.append(meta, quote, reply);

      if (e.note) {
        const note = document.createElement("div");
        note.className = "note";
        note.textContent = `备注：${e.note}`;
        card.append(note);
      }

      const actions = document.createElement("div");
      actions.className = "actions";
      const fav = document.createElement("button");
      fav.textContent = e.favorite ? "取消收藏" : "收藏";
      fav.addEventListener("click", async () => {
        await api(`/api/important-events/${e.id}`, {
          method: "PATCH", body: JSON.stringify({ favorite: !e.favorite }),
        });
        toast(e.favorite ? "已取消收藏" : "已收藏");
        load();
      });
      const noteBtn = document.createElement("button");
      noteBtn.textContent = e.note ? "改备注" : "写备注";
      noteBtn.addEventListener("click", async () => {
        const value = prompt("给这条消息写一句备注：", e.note || "");
        if (value === null) return;
        await api(`/api/important-events/${e.id}`, {
          method: "PATCH", body: JSON.stringify({ note: value }),
        });
        toast("备注已保存");
        load();
      });
      const del = document.createElement("button");
      del.className = "danger";
      del.textContent = "删除";
      del.addEventListener("click", async () => {
        if (!confirm("删除后不可恢复，确定删除这条记录？")) return;
        await api(`/api/important-events/${e.id}`, { method: "DELETE" });
        toast("已删除");
        load();
      });
      actions.append(fav, noteBtn, del);
      card.append(actions);
      list.append(card);
    });
  };

  const load = async () => {
    try {
      const d = await api("/api/important-events");
      render(d.events || []);
    } catch (e) {
      $("#list").innerHTML = '<div class="empty">读取失败，请刷新或重新登录。</div>';
    }
  };
  load();
})();
