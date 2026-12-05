function getCookie(name) {
  const cookies = document.cookie ? document.cookie.split(";") : [];
  for (const cookie of cookies) {
    const [key, ...rest] = cookie.trim().split("=");
    if (key === name) {
      return decodeURIComponent(rest.join("="));
    }
  }
  return null;
}

function showToast(text, type = "info") {
  const container = document.getElementById("toast-container");
  if (!container) {
    return;
  }

  const toast = document.createElement("div");
  toast.className = `toast ${type}`;
  toast.setAttribute("role", "status");
  toast.textContent = text;
  container.appendChild(toast);

  window.setTimeout(() => {
    toast.remove();
  }, 2800);
}

async function fetchJSON(url, options = {}) {
  const csrfToken = getCookie("csrftoken");
  const headers = {
    "X-Requested-With": "XMLHttpRequest",
    ...(options.headers || {}),
  };

  if (options.method && options.method.toUpperCase() !== "GET") {
    headers["X-CSRFToken"] = csrfToken || "";
    if (!headers["Content-Type"]) {
      headers["Content-Type"] = "application/json";
    }
  }

  const response = await fetch(url, { ...options, headers });
  let payload = null;

  try {
    payload = await response.json();
  } catch (_error) {
    payload = null;
  }

  if (response.status === 401) {
    const loginUrl = document.querySelector("[data-login-url]")?.dataset.loginUrl;
    showToast("Войдите, чтобы выполнить действие", "error");
    if (loginUrl) {
      window.setTimeout(() => {
        window.location.href = loginUrl;
      }, 700);
    }
    throw new Error("auth_required");
  }

  if (!response.ok || !payload || payload.ok === false) {
    const message = payload?.error || "Ошибка запроса";
    showToast(message, "error");
    throw new Error(message);
  }

  return payload;
}

const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)");
const scrollBehavior = () => reducedMotion.matches ? "auto" : "smooth";

// Keep the open layout mounted during exit. A second toggle starts from the
// currently painted frame, and only the latest exit may hide the surface.
function disclosureMotion(element, offset = 0) {
  let animation;
  return (opening, finished, immediate = false) => {
    const closed = { opacity: 0 };
    const open = { opacity: 1 };
    if (offset) {
      closed.transform = `translateY(${offset}px)`;
      open.transform = "translateY(0)";
    }
    const from = opening ? closed : open;
    if (animation) {
      const style = getComputedStyle(element);
      from.opacity = style.opacity;
      if (offset) from.transform = style.transform;
      animation.onfinish = null;
      animation.cancel();
      animation = null;
    }
    if (immediate || document.hidden || reducedMotion.matches || !element.animate) {
      finished?.();
      return;
    }
    animation = element.animate([from, opening ? open : closed], {
      duration: opening ? 210 : 150,
      easing: opening ? "cubic-bezier(.2,.7,.2,1)" : "ease-in",
    });
    animation.onfinish = () => {
      animation = null;
      finished?.();
    };
  };
}

function initMobileMenu() {
  const navToggle = document.getElementById("nav-toggle");
  const navMenu = document.getElementById("nav-menu");
  const navOverlay = document.getElementById("nav-overlay");
  if (!navToggle || !navMenu || !navOverlay) {
    return;
  }

  const mobile = window.matchMedia("(max-width: 1024px)");
  const animateMenu = disclosureMotion(navMenu, -6);
  navMenu.inert = mobile.matches;

  const closeMenu = (immediate = false) => {
    if (!navMenu.classList.contains("is-open")) return;
    if (!immediate && navToggle.getAttribute("aria-expanded") !== "true") return;
    navMenu.inert = mobile.matches;
    document.body.classList.remove("has-open-nav");
    navToggle.setAttribute("aria-expanded", "false");
    navToggle.setAttribute("aria-label", "Открыть меню");
    animateMenu(false, () => {
      navMenu.classList.remove("is-open");
      navOverlay.hidden = true;
    }, immediate);
  };

  const openMenu = () => {
    navMenu.inert = false;
    navMenu.classList.add("is-open");
    navOverlay.hidden = false;
    document.body.classList.add("has-open-nav");
    navToggle.setAttribute("aria-expanded", "true");
    navToggle.setAttribute("aria-label", "Закрыть меню");
    animateMenu(true);
  };

  navToggle.addEventListener("click", () => {
    const isOpen = navToggle.getAttribute("aria-expanded") === "true";
    if (isOpen) {
      closeMenu();
      return;
    }
    openMenu();
  });

  navOverlay.addEventListener("click", () => {
    closeMenu();
  });

  navMenu.querySelectorAll("a, button:not(#theme-toggle)").forEach((link) => {
    link.addEventListener("click", () => {
      closeMenu();
    });
  });

  document.addEventListener("click", (event) => {
    if (!navMenu.classList.contains("is-open")) {
      return;
    }
    if (navMenu.contains(event.target) || navToggle.contains(event.target)) {
      return;
    }
    closeMenu();
  });

  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && navToggle.getAttribute("aria-expanded") === "true") {
      closeMenu();
      navToggle.focus();
    }
  });

  mobile.addEventListener("change", () => {
    closeMenu(true);
    navMenu.inert = mobile.matches;
  });
}

function initBackToTop() {
  const backToTopBtn = document.getElementById("back-to-top");
  if (!backToTopBtn) {
    return;
  }

  const updateBackToTop = () => {
    if (window.scrollY > 280) {
      backToTopBtn.classList.add("is-visible");
    } else {
      backToTopBtn.classList.remove("is-visible");
    }
  };

  window.addEventListener("scroll", updateBackToTop, { passive: true });
  updateBackToTop();

  backToTopBtn.addEventListener("click", () => {
    window.scrollTo({ top: 0, behavior: scrollBehavior() });
  });
}

function initStickyHeader() {
  const header = document.getElementById("site-header");
  if (!header) {
    return;
  }

  const onScroll = () => {
    header.classList.toggle("is-scrolled", window.scrollY > 20);
  };

  window.addEventListener("scroll", onScroll, { passive: true });
  onScroll();
}

function initCardReveals() {
  const root = document.documentElement;
  const cards = document.querySelectorAll("main [data-card-reveal]");
  if (!cards.length || !window.IntersectionObserver || !Element.prototype.animate) return;

  const running = new Map();
  const pending = new Set();
  const settle = (card) => {
    observer.unobserve(card);
    pending.delete(card);
    card.dataset.cardReveal = "shown";
    running.get(card)?.cancel();
  };

  const playBatch = (visible) => {
    // Measure the whole batch before animating, including the initial viewport.
    visible.sort((a, b) => a.boundingClientRect.top - b.boundingClientRect.top
      || a.boundingClientRect.left - b.boundingClientRect.left);
    // Compress unusually large batches uniformly; every start stays distinct.
    const step = Math.min(90, 450 / Math.max(1, visible.length - 1));
    visible.forEach(({ target }, index) => {
      settle(target);
      if (reducedMotion.matches || target.matches(":focus-within")) return;
      const animation = target.animate([
        { opacity: 0, transform: "translateY(24px)" },
        { opacity: 1, transform: "none" },
      ], { id: "card-reveal", duration: 600, delay: index * step,
        easing: "cubic-bezier(.32,.06,.22,1)", fill: "backwards" });
      running.set(target, animation);
      animation.onfinish = animation.oncancel = () => running.delete(target);
    });
  };
  const observer = new IntersectionObserver((entries) => {
    playBatch(entries.filter(({ target, isIntersecting }) => isIntersecting && pending.has(target)));
  });

  const observe = (card) => {
    if (card.dataset.cardReveal !== "") return;
    if (reducedMotion.matches || card.matches(":focus-within")) {
      settle(card);
      return;
    }
    card.dataset.cardReveal = "pending";
    pending.add(card);
    observer.observe(card);
  };
  // The first observer delivery uses the final viewport (including Safari
  // page zoom). Measure the first row and subsequent rows through the same path.
  cards.forEach(observe);
  root.classList.add("cards-observed");
  root.classList.remove("cards-loading");

  // A quick flick can take a card out of view during its stagger delay.
  // The 24px allowance accounts for the entrance transform at the lower edge.
  let scrollFrame = 0;
  window.addEventListener("scroll", () => {
    if (!running.size || scrollFrame) return;
    scrollFrame = requestAnimationFrame(() => {
      scrollFrame = 0;
      for (const [card, animation] of running) {
        const box = card.getBoundingClientRect();
        if (box.bottom <= 0 || box.top >= innerHeight + 24) animation.cancel();
      }
    });
  }, { passive: true });
  document.addEventListener("focusin", (event) => {
    const card = event.target.closest("[data-card-reveal]");
    if (card && (pending.has(card) || running.has(card))) settle(card);
  });
  reducedMotion.addEventListener("change", () => {
    if (reducedMotion.matches) {
      pending.forEach(settle);
      running.forEach((animation) => animation.cancel());
    }
  });
  document.addEventListener("visibilitychange", () => {
    if (document.hidden) {
      running.forEach((animation) => animation.cancel());
    } else {
      // Entries delivered to a background tab need a fresh intersection on return.
      pending.forEach((card) => {
        observer.unobserve(card);
        observer.observe(card);
      });
    }
  });
  return observe;
}

// Older WebKit has no View Transitions API. Keep a scriptless, inert copy of
// the old viewport for the duration of the wipe. Only the live page gets input.
function snapshotThemeWave(x, y, radius, commit, signal) {
  const frame = document.createElement("iframe");
  frame.className = "theme-snapshot";
  frame.setAttribute("sandbox", "allow-same-origin");
  frame.setAttribute("aria-hidden", "true");
  frame.tabIndex = -1;
  frame.inert = true;
  document.documentElement.append(frame);
  const snapshot = frame.contentDocument;
  let tick;
  const remove = () => {
    clearTimeout(timeout);
    cancelAnimationFrame(tick);
    frame.remove();
    signal.removeEventListener("abort", remove);
    window.removeEventListener("scroll", finish);
    window.removeEventListener("resize", finish);
  };
  const finish = () => {
    commit();
    remove();
  };
  const timeout = setTimeout(finish, 200);
  signal.addEventListener("abort", remove, { once: true });
  window.addEventListener("scroll", finish, { passive: true });
  window.addEventListener("resize", finish);
  try {
    // about:blank can use quirks mode. Match the portal's standards-mode box model.
    snapshot.open();
    snapshot.write("<!doctype html><html><head></head><body></body></html>");
    snapshot.close();
    snapshot.documentElement.lang = document.documentElement.lang;
    const body = snapshot.importNode(document.body, true);
    body.querySelectorAll("script, iframe, object, embed").forEach((node) => node.remove());
    const images = document.images;
    body.querySelectorAll("img").forEach((image, i) => {
      if (images[i]?.currentSrc) image.src = images[i].currentSrc;
    });
    snapshot.documentElement.dataset.theme = document.documentElement.dataset.theme;
    snapshot.body.replaceWith(body);
    const sheet = snapshot.createElement("link");
    sheet.rel = "stylesheet";
    sheet.href = document.querySelector('link[rel="stylesheet"]').href;
    snapshot.head.append(sheet);
    // Sandboxed WebKit can apply the cached sheets without delivering link.onload.
    const startWhenStyled = () => {
      if (!frame.isConnected) return;
      if (frame.contentWindow.getComputedStyle(body).display !== "flex") {
        tick = requestAnimationFrame(startWhenStyled);
        return;
      }
      clearTimeout(timeout);
      frame.contentWindow.scrollTo({ top: scrollY, left: scrollX, behavior: "instant" });
      // Cloning markup does not copy nested scroll positions.
      const scrollAreas = "#nav-menu, .profile-history, .profile-details, .scores, .auth-shell .auth-form, .dash-checklist > div, #members-forms-container, .team-roster__body";
      const copies = body.querySelectorAll(scrollAreas);
      document.body.querySelectorAll(scrollAreas).forEach((area, index) => {
        if (area.scrollTop || area.scrollLeft) {
          copies[index].scrollTop = area.scrollTop;
          copies[index].scrollLeft = area.scrollLeft;
        }
      });
      frame.style.visibility = "visible";
      commit();
      const start = performance.now();
      const paint = (now) => {
        const t = Math.min(1, Math.max(0, (now - start) / 500));
        const edge = radius * t * (2 - t);
        const mask = `radial-gradient(circle at ${x}px ${y}px, transparent ${edge}px, black ${edge + 1}px)`;
        frame.style.webkitMaskImage = mask;
        frame.style.maskImage = mask;
        if (t < 1) tick = requestAnimationFrame(paint);
        else remove();
      };
      tick = requestAnimationFrame(paint);
    };
    startWhenStyled();
  } catch {
    finish();
  }
}

function initThemeToggle() {
  const toggle = document.getElementById("theme-toggle");
  if (!toggle) {
    return;
  }

  const root = document.documentElement;
  const storageKey = "theme";
  let restoreTransitionsFrame;
  const applyTheme = (theme) => {
    if (root.dataset.theme !== theme) {
      root.classList.add("theme-changing");
      root.dataset.theme = theme;
      // Paint the new palette once before enabling hover transitions again.
      cancelAnimationFrame(restoreTransitionsFrame);
      restoreTransitionsFrame = requestAnimationFrame(() => {
        restoreTransitionsFrame = requestAnimationFrame(() => root.classList.remove("theme-changing"));
      });
    }
    const icon = document.getElementById("site-icon");
    if (icon) icon.href = icon.dataset[theme];
    toggle.setAttribute("aria-checked", theme === "dark" ? "true" : "false");
    toggle.setAttribute("aria-label", theme === "dark" ? "Переключить на светлую тему" : "Переключить на тёмную тему");
  };

  applyTheme(root.dataset.theme);

  let requested = root.dataset.theme;
  let previous;
  let transition;
  toggle.addEventListener("click", () => {
    previous?.abort();
    transition?.skipTransition();
    previous = new AbortController();
    const { signal } = previous;
    requested = requested === "dark" ? "light" : "dark";
    const theme = requested;
    // Persist the click even if a reload interrupts the first animation frame.
    try { window.localStorage.setItem(storageKey, theme); } catch { /* Storage may be disabled. */ }
    let committed = false;
    const commit = () => {
      if (signal.aborted || committed) return;
      committed = true;
      applyTheme(theme);
      showToast(theme === "dark" ? "Темная тема включена" : "Светлая тема включена", "info");
    };
    if (reducedMotion.matches || document.hidden) {
      commit();
      return;
    }
    const rect = toggle.getBoundingClientRect();
    const x = Math.max(0, Math.min(innerWidth, rect.left + rect.width / 2));
    const y = Math.max(0, Math.min(innerHeight, rect.top + rect.height / 2));
    const radius = Math.ceil(Math.hypot(Math.max(x, innerWidth - x), Math.max(y, innerHeight - y))) + 2;
    if (!document.startViewTransition) {
      snapshotThemeWave(x, y, radius, commit, signal);
      return;
    }
    root.style.setProperty("--wave-origin", `${x}px ${y}px`);
    root.style.setProperty("--wave-radius", `${radius}px`);
    transition = document.startViewTransition(commit);
    transition.finished.then(() => {
      if (!signal.aborted) transition = null;
    });
  });
}

function initNewsStripScroll() {
  const strip = document.querySelector("[data-news-strip]");
  const prev = document.querySelector("[data-strip-prev]");
  const next = document.querySelector("[data-strip-next]");
  if (!strip || !prev || !next) {
    return;
  }

  const shift = () => Math.max(260, Math.min(420, Math.round(strip.clientWidth * 0.8)));

  prev.addEventListener("click", () => {
    strip.scrollBy({ left: -shift(), behavior: scrollBehavior() });
  });

  next.addEventListener("click", () => {
    strip.scrollBy({ left: shift(), behavior: scrollBehavior() });
  });
}

function initSmoothAnchors() {
  document.querySelectorAll('a[href^="#"]').forEach((anchor) => {
    anchor.addEventListener("click", (event) => {
      const targetId = anchor.getAttribute("href");
      if (!targetId || targetId === "#") {
        return;
      }
      const target = document.querySelector(targetId);
      if (!target) {
        return;
      }
      event.preventDefault();
      target.scrollIntoView({ behavior: scrollBehavior(), block: "start" });
    });
  });
}

function initAutocomplete() {
  const root = document.querySelector("[data-autocomplete-root]");
  const input = document.querySelector("[data-autocomplete-input]");
  const list = document.querySelector("[data-autocomplete-list]");
  if (!root || !input || !list) {
    return;
  }

  let request;

  const close = () => {
    request?.abort();
    request = null;
    list.replaceChildren();
    list.hidden = true;
  };

  const render = (items) => {
    if (!items.length) {
      close();
      return;
    }

    list.replaceChildren(...items.map((item) => {
      const link = document.createElement("a");
      link.className = "search-autocomplete__item";
      link.href = item.url;
      link.textContent = item.title;
      return link;
    }));
    list.hidden = false;
  };

  input.addEventListener("input", async () => {
    request?.abort();
    const query = input.value.trim();
    if (query.length < 2) {
      close();
      return;
    }
    request = new AbortController();
    const { signal } = request;
    const url = new URL(input.dataset.searchUrl, window.location.origin);
    url.searchParams.set("q", query);
    try {
      const payload = await fetchJSON(url, { signal });
      if (!signal.aborted) render(payload.data?.results || []);
    } catch (_error) {
      if (!signal.aborted) close();
    }
  });

  root.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && (!list.hidden || request)) {
      event.preventDefault();
      close();
      input.focus();
    }
  });
  document.addEventListener("click", (event) => {
    if (!root.contains(event.target)) {
      close();
    }
  });
}

function initLoadMore(observeCard) {
  const button = document.querySelector("[data-load-more]");
  const grid = document.getElementById("news-grid");
  const pagination = document.querySelector("[data-pagination]");
  if (!button || !grid || !pagination) {
    return;
  }

  button.addEventListener("click", async () => {
    const nextUrl = button.dataset.nextUrl;
    if (!nextUrl) {
      return;
    }

    button.disabled = true;
    button.textContent = "Загрузка...";

    try {
      const response = await fetch(nextUrl, { headers: { "X-Requested-With": "XMLHttpRequest" } });
      const html = await response.text();
      const parser = new DOMParser();
      const doc = parser.parseFromString(html, "text/html");

      const incomingCards = doc.querySelectorAll("#news-grid .news-card");
      incomingCards.forEach((card) => {
        grid.appendChild(card);
        observeCard?.(card);
      });

      const nextLink = doc.querySelector("[data-next-page]");
      if (nextLink) {
        button.dataset.nextUrl = nextLink.getAttribute("href") || "";
        button.disabled = false;
        button.textContent = "Показать ещё";
      } else {
        button.remove();
      }

      const currentLabel = pagination.querySelector(".pagination-current");
      const newLabel = doc.querySelector(".pagination-current");
      if (currentLabel && newLabel) {
        currentLabel.textContent = newLabel.textContent;
      }
    } catch (_error) {
      showToast("Не удалось подгрузить новости", "error");
      button.disabled = false;
      button.textContent = "Показать ещё";
    }
  });
}

function initNewsDetailInteractions() {
  const detail = document.querySelector(".news-detail[data-article-id]");
  if (!detail) {
    return;
  }

  const articleId = Number(detail.dataset.articleId);
  const isAuthenticated = detail.dataset.authenticated === "1";
  const reactUrl = detail.dataset.reactUrl;
  const favoriteUrl = detail.dataset.favoriteUrl;
  const subscribeUrl = detail.dataset.subscribeUrl;
  const rateUrl = detail.dataset.rateUrl;
  const statusUrl = detail.dataset.statusUrl;

  const likeCountEl = detail.querySelector("[data-like-count]");
  const dislikeCountEl = detail.querySelector("[data-dislike-count]");
  const favoriteCountEl = detail.querySelector("[data-favorite-count]");
  const ratingAverageEl = detail.querySelector("[data-rating-average]");
  const ratingCountEl = detail.querySelector("[data-rating-count]");

  const reactButtons = detail.querySelectorAll(".js-react-btn");
  const favoriteBtn = detail.querySelector(".js-favorite-btn");
  const subscribeBtn = detail.querySelector(".js-subscribe-btn");
  const rateButtons = detail.querySelectorAll(".js-rate-btn");

  const setReactionState = (type) => {
    reactButtons.forEach((btn) => {
      const active = btn.dataset.type === type;
      btn.classList.toggle("is-active", active);
      btn.setAttribute("aria-pressed", active ? "true" : "false");
    });
  };

  const setRatingState = (value) => {
    rateButtons.forEach((btn) => {
      const active = String(btn.dataset.ratingValue) === String(value || "");
      btn.classList.toggle("is-active", active);
      btn.setAttribute("aria-pressed", active ? "true" : "false");
    });
  };

  const acknowledge = (button) => {
    const icon = button.querySelector("svg");
    if (!icon || reducedMotion.matches || !icon.animate) return;
    icon.animate([
      { scale: "1" },
      { scale: "1.18", offset: 0.4 },
      { scale: "1" },
    ], { duration: 180, easing: "ease-out" });
  };

  reactButtons.forEach((btn) => {
    btn.addEventListener("click", async () => {
      try {
        const payload = await fetchJSON(reactUrl, {
          method: "POST",
          body: JSON.stringify({
            article_id: articleId,
            type: btn.dataset.type,
          }),
        });

        setReactionState(payload.data.reaction);
        acknowledge(btn);
        likeCountEl.textContent = payload.data.counts.likes;
        dislikeCountEl.textContent = payload.data.counts.dislikes;
        showToast(payload.data.action === "removed" ? "Реакция убрана" : "Реакция сохранена", "success");
      } catch (_error) {
        // handled in fetchJSON
      }
    });
  });

  if (favoriteBtn) {
    favoriteBtn.addEventListener("click", async () => {
      try {
        const payload = await fetchJSON(favoriteUrl, {
          method: "POST",
          body: JSON.stringify({ article_id: articleId }),
        });

        acknowledge(favoriteBtn);
        const active = Boolean(payload.data.favorited);
        favoriteBtn.classList.toggle("is-active", active);
        favoriteBtn.setAttribute("aria-pressed", active ? "true" : "false");
        favoriteCountEl.textContent = payload.data.favorites_count;
        showToast(active ? "Добавлено в избранное" : "Удалено из избранного", "success");
      } catch (_error) {
        // handled in fetchJSON
      }
    });
  }

  if (subscribeBtn) {
    subscribeBtn.addEventListener("click", async () => {
      const categoryId = Number(subscribeBtn.dataset.categoryId || "0");
      if (!categoryId) {
        return;
      }

      try {
        const payload = await fetchJSON(subscribeUrl, {
          method: "POST",
          body: JSON.stringify({ category_id: categoryId }),
        });

        const active = Boolean(payload.data.subscribed);
        subscribeBtn.classList.toggle("is-active", active);
        subscribeBtn.setAttribute("aria-pressed", active ? "true" : "false");
        subscribeBtn.textContent = active ? "Отписаться от категории" : "Подписаться на категорию";
        showToast(active ? "Подписка включена" : "Подписка отключена", "success");
      } catch (_error) {
        // handled in fetchJSON
      }
    });
  }

  rateButtons.forEach((btn) => {
    btn.addEventListener("click", async () => {
      if (!rateUrl) {
        return;
      }
      try {
        const payload = await fetchJSON(rateUrl, {
          method: "POST",
          body: JSON.stringify({
            article_id: articleId,
            value: Number(btn.dataset.ratingValue),
          }),
        });
        const rating = payload.data?.rating || {};
        setRatingState(payload.data?.user_rating);
        if (ratingAverageEl) {
          ratingAverageEl.textContent =
            typeof rating.average === "number" ? String(rating.average) : "—";
        }
        if (ratingCountEl && typeof rating.count === "number") {
          ratingCountEl.textContent = String(rating.count);
        }
        showToast(payload.data?.action === "removed" ? "Оценка снята" : "Оценка сохранена", "success");
      } catch (_error) {
        // handled in fetchJSON
      }
    });
  });

  if (isAuthenticated) {
    fetchJSON(`${statusUrl}?article_id=${articleId}`, { method: "GET" })
      .then((payload) => {
        const data = payload.data || {};
        if (data.liked) {
          setReactionState("like");
        } else if (data.disliked) {
          setReactionState("dislike");
        } else {
          setReactionState(null);
        }
        if (typeof data.counts?.likes === "number") {
          likeCountEl.textContent = data.counts.likes;
        }
        if (typeof data.counts?.dislikes === "number") {
          dislikeCountEl.textContent = data.counts.dislikes;
        }
        if (favoriteBtn) {
          favoriteBtn.classList.toggle("is-active", Boolean(data.favorited));
          favoriteBtn.setAttribute("aria-pressed", Boolean(data.favorited) ? "true" : "false");
        }
        if (typeof data.user_rating === "number") {
          setRatingState(data.user_rating);
        } else {
          setRatingState(null);
        }
        if (ratingAverageEl && data.rating) {
          ratingAverageEl.textContent =
            typeof data.rating.average === "number" ? String(data.rating.average) : "—";
        }
        if (ratingCountEl && data.rating && typeof data.rating.count === "number") {
          ratingCountEl.textContent = String(data.rating.count);
        }
      })
      .catch(() => {
        // no-op
      });
  }
}

function initCopyLinkButtons() {
  document.querySelectorAll(".js-copy-link-btn").forEach((btn) => {
    btn.addEventListener("click", async () => {
      try {
        await navigator.clipboard.writeText(window.location.href);
        showToast("Ссылка скопирована", "success");
      } catch (_error) {
        showToast("Не удалось скопировать ссылку", "error");
      }
    });
  });
}

function initShareModal() {
  const modal = document.querySelector("[data-share-modal]");
  const openBtn = document.querySelector(".js-open-share-modal");
  if (!modal || !openBtn) {
    return;
  }

  const dialog = modal.querySelector(".share-modal__dialog");
  const animateDialog = disclosureMotion(dialog, 6);
  const animateBackdrop = disclosureMotion(modal.querySelector(".share-modal__overlay"));
  const controls = dialog.querySelectorAll("a[href], button");

  const close = () => {
    if (modal.hidden || modal.inert) return;
    modal.inert = true;
    openBtn.focus({ preventScroll: true });
    document.body.classList.remove("modal-open");
    animateBackdrop(false);
    animateDialog(false, () => { modal.hidden = true; });
  };

  openBtn.addEventListener("click", () => {
    modal.hidden = false;
    modal.inert = false;
    document.body.classList.add("modal-open");
    animateBackdrop(true);
    animateDialog(true);
    controls[0].focus({ preventScroll: true });
  });

  dialog.addEventListener("keydown", (event) => {
    if (event.key !== "Tab") return;
    const first = controls[0];
    const last = controls[controls.length - 1];
    if (event.shiftKey && document.activeElement === first) {
      event.preventDefault();
      last.focus();
    } else if (!event.shiftKey && document.activeElement === last) {
      event.preventDefault();
      first.focus();
    }
  });

  modal.querySelectorAll(".js-close-share-modal").forEach((btn) => {
    btn.addEventListener("click", close);
  });

  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && !modal.hidden) {
      close();
    }
  });
}

function initMatchesFilters() {
  const details = document.querySelector("[data-matches-filters]");
  if (!details) {
    return;
  }

  const hasActive = details.dataset.hasActive === "1";
  if (window.matchMedia("(max-width: 739px)").matches && !hasActive) {
    details.open = false;
  }
}

function initFilterChipState() {
  const syncGroup = (input) => {
    const groupName = input.getAttribute("name");
    if (!groupName || !input.form) {
      return;
    }

    const selector = `input[type="radio"][name="${window.CSS && window.CSS.escape ? window.CSS.escape(groupName) : groupName}"]`;
    input.form.querySelectorAll(selector).forEach((radio) => {
      const chip = radio.closest(".filter-chip");
      if (!chip) {
        return;
      }
      const active = radio.checked;
      chip.classList.toggle("is-active", active);
      chip.setAttribute("aria-pressed", active ? "true" : "false");
    });
  };

  document.querySelectorAll(".filter-chip").forEach((chip) => {
    const input = chip.querySelector("input[type='radio']");
    if (!input) {
      return;
    }

    syncGroup(input);

    input.addEventListener("change", () => {
      syncGroup(input);
      if (!reducedMotion.matches) {
        chip.animate?.([{ opacity: 0.72 }, { opacity: 1 }], { duration: 140 });
      }
    });
  });
}

function initCommentsAjax() {
  const detail = document.querySelector(".news-detail[data-article-id]");
  const form = document.querySelector("[data-comments-form]");
  const list = document.querySelector("[data-comments-list]");
  const count = document.querySelector("[data-comments-count]");

  if (!detail || !list) {
    return;
  }

  const articleId = Number(detail.dataset.articleId);
  const isAuthenticated = detail.dataset.authenticated === "1";
  const addUrl = detail.dataset.commentsAddUrl;
  const deleteUrl = detail.dataset.commentsDeleteUrl;

  if (form) {
    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      const textarea = form.querySelector("textarea[name='text']");
      const text = textarea?.value?.trim() || "";
      if (!text) {
        showToast("Введите текст комментария", "error");
        return;
      }

      try {
        const payload = await fetchJSON(addUrl, {
          method: "POST",
          body: JSON.stringify({ article_id: articleId, text }),
        });

        const empty = list.querySelector("[data-empty-comments]");
        if (empty) {
          empty.remove();
        }

        list.insertAdjacentHTML("afterbegin", payload.data.html);
        textarea.value = "";

        if (count) {
          count.textContent = String(Number(count.textContent || "0") + 1);
        }

        showToast("Комментарий добавлен", "success");
      } catch (_error) {
        // handled in fetchJSON
      }
    });
  }

  list.addEventListener("click", async (event) => {
    const button = event.target.closest(".js-comment-delete");
    if (!button) {
      return;
    }

    const commentId = Number(button.dataset.commentId || "0");
    if (!commentId) {
      return;
    }

    try {
      await fetchJSON(deleteUrl, {
        method: "POST",
        body: JSON.stringify({ comment_id: commentId }),
      });

      const node = list.querySelector(`[data-comment-id="${commentId}"]`);
      if (node) {
        node.remove();
      }

      if (count) {
        const next = Math.max(0, Number(count.textContent || "0") - 1);
        count.textContent = String(next);
        if (next === 0 && !list.querySelector("[data-empty-comments]")) {
          list.innerHTML = '<p class="muted" data-empty-comments>Комментариев пока нет.</p>';
        }
      }

      showToast("Комментарий удален", "success");
    } catch (_error) {
      // handled in fetchJSON
    }
  });
}

function initPasswordToggles() {
  document.querySelectorAll("[data-password-toggle]").forEach((button) => {
    button.addEventListener("click", () => {
      const inputId = button.dataset.targetId;
      if (!inputId) {
        return;
      }
      const input = document.getElementById(inputId);
      if (!input) {
        return;
      }
      const showing = input.getAttribute("type") === "text";
      input.setAttribute("type", showing ? "password" : "text");
      button.textContent = showing ? "Показать" : "Скрыть";
      button.setAttribute("aria-label", showing ? "Показать пароль" : "Скрыть пароль");
    });
  });
}

function initAuthFieldA11y() {
  document.querySelectorAll(".form-row").forEach((row) => {
    const input = row.querySelector("input, textarea, select");
    const error = row.querySelector(".field-error[id]");
    if (!input) return;
    const help = row.querySelector(".help-text[id]");
    const descriptions = [help?.id, error?.id].filter(Boolean);
    if (descriptions.length) input.setAttribute("aria-describedby", descriptions.join(" "));
    if (error) input.setAttribute("aria-invalid", "true");
  });
}

document.addEventListener("DOMContentLoaded", () => {
  initMobileMenu();
  initBackToTop();
  initStickyHeader();
  initThemeToggle();
  initSmoothAnchors();
  initAutocomplete();
  initLoadMore(initCardReveals());
  initNewsDetailInteractions();
  initCopyLinkButtons();
  initShareModal();
  initMatchesFilters();
  initFilterChipState();
  initCommentsAjax();
  initNewsStripScroll();
  initPasswordToggles();
  initAuthFieldA11y();
});

window.showToast = showToast;
