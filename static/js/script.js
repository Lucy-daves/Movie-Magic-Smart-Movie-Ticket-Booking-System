/* ═══════════════════════════════════════════════════════════════════════════
   CinePlex — script.js
   Global interactions: hero slideshow, scroll animations, navbar scroll
   ═══════════════════════════════════════════════════════════════════════════ */

document.addEventListener('DOMContentLoaded', () => {

  /* ── Navbar scroll effect ─────────────────────────────────────────────── */
  const nav = document.querySelector('.cpx-nav');
  if (nav) {
    const onScroll = () => {
      if (window.scrollY > 60) {
        nav.style.background = 'rgba(6,6,6,0.97)';
      } else {
        nav.style.background = 'rgba(10,10,10,0.85)';
      }
    };
    window.addEventListener('scroll', onScroll, { passive: true });
  }

  /* ── Hero slideshow ───────────────────────────────────────────────────── */
  const dots   = document.querySelectorAll('.hero-dot');
  const slides = document.querySelectorAll('.hero-bg-slide');

  if (dots.length && slides.length) {
    let current = 0;
    let timer;

    function goToSlide(idx) {
      // BG slides
      slides.forEach(s => s.classList.remove('active'));
      slides[idx]?.classList.add('active');

      // Dots
      dots.forEach(d => d.classList.remove('active'));
      dots[idx]?.classList.add('active');

      // Text swap
      const dot = dots[idx];
      if (dot) {
        const titleEl   = document.getElementById('heroTitle');
        const metaEl    = document.getElementById('heroMeta');
        const descEl    = document.getElementById('heroDesc');
        const posterEl  = document.getElementById('heroPoster');
        const btnEl     = document.getElementById('heroBtn');

        if (titleEl)  animSwap(titleEl,  dot.dataset.title);
        if (descEl)   animSwap(descEl,   dot.dataset.desc + '…');
        if (posterEl) {
          posterEl.style.opacity = '0';
          setTimeout(() => {
            posterEl.src = dot.dataset.poster;
            posterEl.style.opacity = '1';
          }, 200);
        }
        if (metaEl) {
          metaEl.innerHTML = `
            <span class="badge-genre">${dot.dataset.genre}</span>
            <span class="hero-rating"><i class="bi bi-star-fill"></i> ${dot.dataset.rating}</span>
            <span class="hero-duration"><i class="bi bi-clock"></i> ${dot.dataset.duration}</span>
          `;
        }
        if (btnEl) {
          btnEl.href = `/movie/${dot.dataset.movieId}`;
        }
      }

      current = idx;
    }

    function animSwap(el, text) {
      el.style.opacity = '0';
      el.style.transform = 'translateY(10px)';
      setTimeout(() => {
        el.textContent = text;
        el.style.transition = 'opacity 0.4s ease, transform 0.4s ease';
        el.style.opacity = '1';
        el.style.transform = 'translateY(0)';
      }, 200);
    }

    function startTimer() {
      clearInterval(timer);
      timer = setInterval(() => {
        goToSlide((current + 1) % dots.length);
      }, 5000);
    }

    // Dot click
    dots.forEach((dot, i) => {
      dot.addEventListener('click', () => {
        goToSlide(i);
        startTimer();
      });
    });

    // Poster transition
    const posterEl = document.getElementById('heroPoster');
    if (posterEl) {
      posterEl.style.transition = 'opacity 0.35s ease';
    }

    startTimer();
  }

  /* ── Scroll-reveal cards ──────────────────────────────────────────────── */
  const revealEls = document.querySelectorAll('[data-aos]');
  if (revealEls.length) {
    const io = new IntersectionObserver((entries) => {
      entries.forEach(entry => {
        if (entry.isIntersecting) {
          const el = entry.target;
          const delay = el.dataset.aosDelay || 0;
          setTimeout(() => {
            el.style.opacity = '1';
            el.style.transform = 'translateY(0)';
          }, Number(delay));
          io.unobserve(el);
        }
      });
    }, { threshold: 0.12 });

    revealEls.forEach(el => {
      el.style.opacity = '0';
      el.style.transform = 'translateY(28px)';
      el.style.transition = 'opacity 0.5s ease, transform 0.5s ease';
      io.observe(el);
    });
  }

});

/* ── Password visibility toggle ───────────────────────────────────────────── */
function togglePwd(inputId, btn) {
  const input = document.getElementById(inputId);
  const icon  = btn.querySelector('i');
  if (input.type === 'password') {
    input.type = 'text';
    icon.className = 'bi bi-eye-slash';
  } else {
    input.type = 'password';
    icon.className = 'bi bi-eye';
  }
}

/* ── Auto-dismiss flash toasts after 4 s ─────────────────────────────────── */
document.addEventListener('DOMContentLoaded', () => {
  document.querySelectorAll('.flash-toast').forEach(el => {
    setTimeout(() => {
      el.style.transition = 'opacity 0.4s ease';
      el.style.opacity    = '0';
      setTimeout(() => el.remove(), 400);
    }, 4000);
  });
});
