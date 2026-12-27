/*
 * AI.ORDER — Official 30-Game Food Arcade
 * 30 real, playable, mobile-touch & desktop-ready mini-games while waiting for food.
 * Tracks XP, Foodie Coins, Level, and per-game High Scores in localStorage (demo fun).
 */
(function () {
  const STORE_KEY = 'ai_order_arcade30_v1';

  function loadStats() {
    try {
      const s = JSON.parse(localStorage.getItem(STORE_KEY) || 'null');
      if (s && typeof s === 'object') return s;
    } catch {}
    return { xp: 0, coins: 100, played: 0, best: {} };
  }

  function saveStats(st) {
    try { localStorage.setItem(STORE_KEY, JSON.stringify(st)); } catch {}
  }

  function award(gameId, score, xpGain, coinGain) {
    const st = loadStats();
    st.xp += Math.max(0, Math.round(xpGain || 0));
    st.coins += Math.max(0, Math.round(coinGain || 0));
    st.played += 1;
    if (score > (st.best[gameId] || 0)) st.best[gameId] = score;
    saveStats(st);
    const bar = document.getElementById('a30StatsBar');
    if (bar) bar.innerHTML = renderStatsHtml();
  }

  function levelName(xp) {
    if (xp >= 2000) return '👑 Culinary Legend';
    if (xp >= 1000) return '🔥 Spice Master';
    if (xp >= 400) return '👨‍🍳 Sous Chef';
    return '🍽️ Foodie Rookie';
  }

  function renderStatsHtml() {
    const st = loadStats();
    const lv = Math.floor(st.xp / 200) + 1;
    return `
      <span class="tag">${levelName(st.xp)} • Lv.${lv}</span>
      <span class="tag" style="color:var(--price);">⚡ ${st.xp} XP</span>
      <span class="tag" style="color:#6ee7b7;">🪙 ${st.coins}</span>
      <span class="subtle">${st.played} plays</span>
    `;
  }

  let activeCleanup = null;
  function setCleanup(fn) {
    if (typeof activeCleanup === 'function') {
      try { activeCleanup(); } catch {}
    }
    activeCleanup = fn || null;
  }

  const rand = (n) => Math.floor(Math.random() * n);
  const pick = (arr) => arr[rand(arr.length)];
  const btnCss = 'padding:8px 14px;border-radius:999px;border:1px solid var(--border);background:var(--surface);color:var(--text);font-size:12.5px;font-weight:700;cursor:pointer;';
  const primaryBtn = 'padding:9px 18px;border-radius:999px;border:none;background:linear-gradient(90deg,var(--accent),var(--accent-end));color:var(--accent-text);font-size:13px;font-weight:800;cursor:pointer;';

  function finishBanner(el, gameId, score, unit = 'pts') {
    const xp = Math.max(10, Math.min(80, Math.round(score * 1.5)));
    const coins = Math.max(5, Math.min(60, Math.round(score * 0.8)));
    award(gameId, score, xp, coins);
    const st = loadStats();
    const box = document.createElement('div');
    box.className = 'order-item';
    box.style.cssText = 'margin-top:10px;text-align:center;border-color:var(--accent-border);';
    box.innerHTML = `<div style="font-size:16px;font-weight:800;color:var(--price);">Done! ${score} ${unit}</div><div class="subtle">Best: ${st.best[gameId] || score} ${unit} • +${xp} XP • +${coins} 🪙</div>`;
    el.appendChild(box);
  }

  // ==================== 30 REAL PLAYABLE GAMES ====================
  const GAMES = [
    // 1. Catch the Food
    {
      id: 'catch', icon: '🍽️', name: 'Catch the Food', cat: 'Arcade', desc: 'Catch dishes, avoid bombs (20s)',
      run(el) {
        let score = 0, time = 20;
        const foods = ['🍛', '🍕', '🍔', '🌮', '🍜', '🍩', '🍟', '🥘'];
        el.innerHTML = `<div style="display:flex;justify-content:space-between;font-weight:700;margin-bottom:6px;"><span id="gS">Score: 0</span><span id="gT">20s</span></div><div id="gArea" style="position:relative;height:240px;background:#0a0f1a;border:1px solid var(--border);border-radius:14px;overflow:hidden;"></div>`;
        const area = el.querySelector('#gArea');
        const sp = setInterval(() => {
          const isBomb = Math.random() < 0.24;
          const b = document.createElement('button');
          b.type = 'button';
          b.textContent = isBomb ? '💣' : pick(foods);
          b.style.cssText = `position:absolute;left:${8 + rand(80)}%;top:-36px;font-size:28px;background:none;border:none;cursor:pointer;transition:top 2.2s linear;`;
          area.appendChild(b);
          requestAnimationFrame(() => { b.style.top = '245px'; });
          b.onclick = () => {
            score = Math.max(0, score + (isBomb ? -5 : 10));
            el.querySelector('#gS').textContent = `Score: ${score}`;
            b.remove();
          };
          setTimeout(() => b.remove(), 2300);
        }, 560);
        const tm = setInterval(() => {
          time--;
          el.querySelector('#gT').textContent = `${time}s`;
          if (time <= 0) { clearInterval(sp); clearInterval(tm); finishBanner(el, 'catch', score); }
        }, 1000);
        return () => { clearInterval(sp); clearInterval(tm); };
      },
    },
    // 2. Memory Match
    {
      id: 'memory', icon: '🃏', name: 'Food Memory Match', cat: 'Puzzle', desc: 'Match all 6 food pairs',
      run(el) {
        const pair = ['🍛', '🍕', '🍔', '🌮', '🍩', '☕'];
        const deck = [...pair, ...pair].sort(() => Math.random() - 0.5);
        let open = [], matched = 0, moves = 0, lock = false;
        el.innerHTML = `<div class="subtle" id="gM" style="margin-bottom:8px;">Moves: 0 • Pairs: 0/6</div><div id="gG" style="display:grid;grid-template-columns:repeat(4,1fr);gap:8px;"></div>`;
        const grid = el.querySelector('#gG');
        deck.forEach((em, idx) => {
          const c = document.createElement('button');
          c.type = 'button'; c.textContent = '❓';
          c.style.cssText = 'height:58px;font-size:24px;border-radius:12px;border:1px solid var(--border);background:var(--surface);cursor:pointer;';
          c.onclick = () => {
            if (lock || c.dataset.done || open.some(o => o.i === idx)) return;
            c.textContent = em; open.push({ c, em, i: idx });
            if (open.length === 2) {
              moves++; lock = true;
              if (open[0].em === open[1].em) {
                open.forEach(o => { o.c.dataset.done = '1'; o.c.style.background = 'rgba(16,185,129,0.22)'; });
                matched++; open = []; lock = false;
                if (matched === 6) finishBanner(el, 'memory', Math.max(10, 100 - moves * 4));
              } else {
                setTimeout(() => { open.forEach(o => { o.c.textContent = '❓'; }); open = []; lock = false; }, 520);
              }
              el.querySelector('#gM').textContent = `Moves: ${moves} • Pairs: ${matched}/6`;
            }
          };
          grid.appendChild(c);
        });
      },
    },
    // 3. Tic-Tac-Toe
    {
      id: 'ttt', icon: '❌', name: 'Dosa vs Pizza', cat: 'Puzzle', desc: 'Beat the AI in Tic-Tac-Toe',
      run(el) {
        let board = Array(9).fill(''), over = false;
        const wins = [[0,1,2],[3,4,5],[6,7,8],[0,3,6],[1,4,7],[2,5,8],[0,4,8],[2,4,6]];
        const check = () => { for (const [a,b,c] of wins) if (board[a] && board[a] === board[b] && board[a] === board[c]) return board[a]; return board.includes('') ? null : 'draw'; };
        el.innerHTML = `<div id="gSt" style="font-weight:700;margin-bottom:8px;">You: 🥞 • AI: 🍕</div><div id="gB" style="display:grid;grid-template-columns:repeat(3,1fr);gap:8px;max-width:240px;margin:0 auto;"></div>`;
        const draw = () => {
          const box = el.querySelector('#gB'); box.innerHTML = '';
          board.forEach((v, i) => {
            const b = document.createElement('button');
            b.type = 'button'; b.textContent = v;
            b.style.cssText = 'height:68px;font-size:28px;border-radius:12px;border:1px solid var(--border);background:var(--surface);cursor:pointer;';
            b.onclick = () => {
              if (over || board[i]) return;
              board[i] = '🥞';
              let w = check();
              if (!w) {
                const empty = board.map((x, j) => x ? -1 : j).filter(j => j >= 0);
                if (empty.length) board[pick(empty)] = '🍕';
                w = check();
              }
              draw();
              if (w) {
                over = true;
                el.querySelector('#gSt').textContent = w === '🥞' ? 'You Win! 🎉' : (w === '🍕' ? 'AI Wins!' : 'Draw!');
                finishBanner(el, 'ttt', w === '🥞' ? 50 : (w === 'draw' ? 20 : 10));
              }
            };
            box.appendChild(b);
          });
        };
        draw();
      },
    },
    // 4. Karnataka Food Quiz
    {
      id: 'knquiz', icon: '🧠', name: 'Karnataka Food Quiz', cat: 'Quiz', desc: 'Test Namma Oota knowledge',
      run(el) {
        const qs = [
          ['Which city is famous for Benne Masala Dosa?', ['Davangere', 'Bidar', 'Raichur', 'Kolar'], 0],
          ['Ragi Mudde is traditionally paired with?', ['Bassaru', 'Sambar Rice', 'Pav Bhaji', 'Kulfi'], 0],
          ['Famous sweet of Dharwad?', ['Dharwad Peda', 'Rasgulla', 'Jalebi', 'Barfi'], 0],
          ['Coorg famous pork dish?', ['Pandi Curry', 'Kori Rotti', 'Bisi Bele Bath', 'Girmit'], 0],
          ['North Karnataka staple flatbread?', ['Jolada Rotti', 'Naan', 'Kulcha', 'Neer Dosa'], 0],
          ['Sweet made with besan, sugar & ghee from Mysuru?', ['Mysore Pak', 'Chiroti', 'Karanji', 'Payasa'], 0],
        ];
        let i = 0, sc = 0;
        const show = () => {
          if (i >= qs.length) { finishBanner(el, 'knquiz', sc); return; }
          const [q, opts, ans] = qs[i];
          el.innerHTML = `<div class="subtle">Q${i+1}/${qs.length} • Score: ${sc}</div><div style="font-size:15px;font-weight:700;margin:8px 0;">${q}</div><div style="display:grid;gap:7px;">${opts.map((o, k) => `<button type="button" data-k="${k}" style="${btnCss}text-align:left;">${o}</button>`).join('')}</div>`;
          el.querySelectorAll('[data-k]').forEach(b => b.onclick = () => { if (Number(b.dataset.k) === ans) sc += 20; i++; show(); });
        };
        show();
      },
    },
    // 5. Whack-a-Dish
    {
      id: 'whack', icon: '🔨', name: 'Whack-a-Dish', cat: 'Arcade', desc: 'Tap popping dishes fast (15s)',
      run(el) {
        let sc = 0, time = 15, active = -1;
        el.innerHTML = `<div style="display:flex;justify-content:space-between;font-weight:700;margin-bottom:8px;"><span id="gS">Score: 0</span><span id="gT">15s</span></div><div id="gG" style="display:grid;grid-template-columns:repeat(3,1fr);gap:8px;max-width:260px;margin:0 auto;">${Array.from({length:9},(_,i)=>`<button data-i="${i}" style="height:68px;font-size:28px;border-radius:14px;border:1px solid var(--border);background:var(--surface);cursor:pointer;">🍽</button>`).join('')}</div>`;
        const cells = Array.from(el.querySelectorAll('[data-i]'));
        cells.forEach((c, idx) => c.onclick = () => { if (idx === active) { sc += 10; el.querySelector('#gS').textContent = `Score: ${sc}`; active = -1; c.textContent = '💥'; } });
        const pop = setInterval(() => {
          cells.forEach(c => { c.textContent = '🍽'; c.style.borderColor = 'var(--border)'; });
          active = rand(9);
          cells[active].textContent = pick(['🍛','🍔','🍕','🥟','🍩','🌮']);
          cells[active].style.borderColor = 'var(--accent)';
        }, 620);
        const tm = setInterval(() => { time--; el.querySelector('#gT').textContent = `${time}s`; if (time <= 0) { clearInterval(pop); clearInterval(tm); finishBanner(el, 'whack', sc); } }, 1000);
        return () => { clearInterval(pop); clearInterval(tm); };
      },
    },
    // 6. Dish Word Scramble
    {
      id: 'scramble', icon: '🔤', name: 'Dish Word Scramble', cat: 'Word', desc: 'Unscramble popular dish names',
      run(el) {
        const words = ['BIRYANI', 'SAMOSA', 'PANEER', 'IDLI', 'DOSA', 'PIZZA', 'NOODLES', 'CHAKLI', 'HOLIGE', 'VADA'];
        let round = 0, sc = 0;
        const next = () => {
          if (round >= 5) { finishBanner(el, 'scramble', sc); return; }
          const w = words[rand(words.length)];
          const scram = w.split('').sort(() => Math.random() - 0.5).join('');
          el.innerHTML = `<div class="subtle">Round ${round+1}/5 • Score: ${sc}</div><div style="font-size:26px;font-weight:800;letter-spacing:4px;text-align:center;margin:14px 0;color:var(--price);">${scram}</div><div style="display:flex;gap:8px;"><input id="gIn" placeholder="Type dish name..." style="flex:1;margin:0;padding:10px;border-radius:10px;border:1px solid var(--border);background:var(--bg);color:var(--text);" /><button id="gGo" style="${primaryBtn}">Check</button></div><div id="gMsg" class="subtle" style="margin-top:6px;"></div>`;
          el.querySelector('#gGo').onclick = () => {
            if (el.querySelector('#gIn').value.trim().toUpperCase() === w) { sc += 20; }
            round++; next();
          };
        };
        next();
      },
    },
    // 7. Lucky Spin Wheel
    {
      id: 'spin', icon: '🎡', name: 'Lucky Coupon Wheel', cat: 'Luck', desc: 'Spin for fun demo reward badges',
      run(el) {
        const prizes = ['₹50 Demo Coupon', 'Free Coffee Badge', '2× XP Boost', '+80 Foodie Coins', 'Chef Crown', 'Try Again'];
        el.innerHTML = `<div style="text-align:center;padding:14px 0;"><div id="gW" style="width:126px;height:126px;margin:0 auto 12px;border-radius:50%;background:conic-gradient(#f59e0b,#10b981,var(--accent),#ec4899,#8b5cf6,#ef4444);display:grid;place-items:center;font-size:38px;transition:transform 1.2s cubic-bezier(.17,.67,.2,1);">🎡</div><button id="gSp" style="${primaryBtn}">Spin Now!</button><div id="gRes" style="margin-top:10px;font-weight:800;color:#6ee7b7;"></div></div>`;
        let deg = 0;
        el.querySelector('#gSp').onclick = () => {
          deg += 720 + rand(360);
          el.querySelector('#gW').style.transform = `rotate(${deg}deg)`;
          setTimeout(() => {
            const prize = pick(prizes);
            el.querySelector('#gRes').textContent = `🎉 You got: ${prize} (demo fun!)`;
            award('spin', 25, 25, prize.includes('80') ? 80 : 20);
          }, 1220);
        };
      },
    },
    // 8. Biryani Snake
    {
      id: 'snake', icon: '🐍', name: 'Biryani Snake', cat: 'Arcade', desc: 'Classic snake eating biryani',
      run(el) {
        const size = 12;
        let snake = [[5, 5], [4, 5]], dir = [1, 0], food = [8, 5], sc = 0, alive = true;
        el.innerHTML = `<div style="font-weight:700;margin-bottom:6px;" id="gS">Score: 0</div><canvas id="gC" width="240" height="240" style="display:block;margin:0 auto;background:#0a0f1a;border:1px solid var(--border);border-radius:12px;"></canvas><div style="display:grid;grid-template-columns:repeat(3,48px);gap:5px;justify-content:center;margin-top:8px;"><span></span><button data-d="0,-1" style="${btnCss}">▲</button><span></span><button data-d="-1,0" style="${btnCss}">◀</button><button data-d="0,1" style="${btnCss}">▼</button><button data-d="1,0" style="${btnCss}">▶</button></div>`;
        const ctx = el.querySelector('#gC').getContext('2d');
        const setD = (x, y) => { if (x !== -dir[0] || y !== -dir[1]) dir = [x, y]; };
        el.querySelectorAll('[data-d]').forEach(b => b.onclick = () => { const [x, y] = b.dataset.d.split(',').map(Number); setD(x, y); });
        const kd = (e) => {
          if (e.key === 'ArrowUp') setD(0, -1); else if (e.key === 'ArrowDown') setD(0, 1);
          else if (e.key === 'ArrowLeft') setD(-1, 0); else if (e.key === 'ArrowRight') setD(1, 0);
        };
        window.addEventListener('keydown', kd);
        const loop = setInterval(() => {
          if (!alive) return;
          const head = [snake[0][0] + dir[0], snake[0][1] + dir[1]];
          if (head[0] < 0 || head[1] < 0 || head[0] >= size || head[1] >= size || snake.some(s => s[0] === head[0] && s[1] === head[1])) {
            alive = false; clearInterval(loop); window.removeEventListener('keydown', kd); finishBanner(el, 'snake', sc); return;
          }
          snake.unshift(head);
          if (head[0] === food[0] && head[1] === food[1]) {
            sc += 10; el.querySelector('#gS').textContent = `Score: ${sc}`;
            food = [rand(size), rand(size)];
          } else snake.pop();
          ctx.clearRect(0, 0, 240, 240);
          ctx.fillStyle = '#f59e0b'; ctx.fillRect(food[0] * 20 + 2, food[1] * 20 + 2, 16, 16);
          snake.forEach((s, i) => { ctx.fillStyle = i === 0 ? '#10b981' : '#34d399'; ctx.fillRect(s[0] * 20 + 1, s[1] * 20 + 1, 18, 18); });
        }, 210);
        return () => { clearInterval(loop); window.removeEventListener('keydown', kd); };
      },
    },
    // 9. Pizza Brick Breaker
    {
      id: 'breaker', icon: '🧱', name: 'Pizza Brick Breaker', cat: 'Arcade', desc: 'Bounce ball & smash crust bricks',
      run(el) {
        let px = 110, bx = 140, by = 160, vx = 2.6, vy = -2.6, sc = 0;
        const bricks = [];
        for (let r = 0; r < 3; r++) for (let c = 0; c < 6; c++) bricks.push({ x: c * 46 + 4, y: r * 18 + 14, alive: true });
        el.innerHTML = `<div style="font-weight:700;margin-bottom:6px;" id="gS">Score: 0</div><canvas id="gC" width="280" height="200" style="display:block;margin:0 auto;background:#0a0f1a;border:1px solid var(--border);border-radius:12px;touch-action:none;"></canvas>`;
        const cv = el.querySelector('#gC'), ctx = cv.getContext('2d');
        cv.onpointermove = (e) => { const rect = cv.getBoundingClientRect(); px = Math.max(0, Math.min(220, ((e.clientX - rect.left) / rect.width) * 280 - 30)); };
        const loop = setInterval(() => {
          bx += vx; by += vy;
          if (bx < 6 || bx > 274) vx = -vx;
          if (by < 6) vy = -vy;
          if (by > 180 && bx > px && bx < px + 60) vy = -Math.abs(vy);
          bricks.forEach(b => {
            if (b.alive && bx > b.x && bx < b.x + 42 && by > b.y && by < b.y + 14) { b.alive = false; vy = -vy; sc += 10; el.querySelector('#gS').textContent = `Score: ${sc}`; }
          });
          if (by > 205 || bricks.every(b => !b.alive)) { clearInterval(loop); finishBanner(el, 'breaker', sc); return; }
          ctx.clearRect(0, 0, 280, 200);
          bricks.forEach(b => { if (b.alive) { ctx.fillStyle = '#f59e0b'; ctx.fillRect(b.x, b.y, 42, 13); } });
          ctx.fillStyle = 'var(--accent)'; ctx.fillRect(px, 184, 60, 8);
          ctx.fillStyle = '#ef4444'; ctx.beginPath(); ctx.arc(bx, by, 6, 0, Math.PI * 2); ctx.fill();
        }, 20);
        return () => clearInterval(loop);
      },
    },
    // 10. Flying Dosa (Flappy)
    {
      id: 'flappy', icon: '🐦', name: 'Flying Dosa', cat: 'Arcade', desc: 'Tap to fly through gaps',
      run(el) {
        let y = 90, vy = 0, pipeX = 280, gapY = 70, sc = 0;
        el.innerHTML = `<div style="font-weight:700;margin-bottom:6px;" id="gS">Score: 0 (Tap canvas to jump!)</div><canvas id="gC" width="280" height="200" style="display:block;margin:0 auto;background:#0a0f1a;border:1px solid var(--border);border-radius:12px;cursor:pointer;"></canvas>`;
        const cv = el.querySelector('#gC'), ctx = cv.getContext('2d');
        cv.onpointerdown = () => { vy = -5.4; };
        const loop = setInterval(() => {
          vy += 0.35; y += vy; pipeX -= 3;
          if (pipeX < -30) { pipeX = 280; gapY = 40 + rand(80); sc += 10; el.querySelector('#gS').textContent = `Score: ${sc}`; }
          const hit = (pipeX < 68 && pipeX > 18 && (y < gapY || y > gapY + 66)) || y < 0 || y > 195;
          if (hit) { clearInterval(loop); finishBanner(el, 'flappy', sc); return; }
          ctx.clearRect(0, 0, 280, 200);
          ctx.fillStyle = '#10b981'; ctx.fillRect(pipeX, 0, 28, gapY); ctx.fillRect(pipeX, gapY + 66, 28, 200);
          ctx.font = '22px serif'; ctx.fillText('🥞', 40, y + 8);
        }, 25);
        return () => clearInterval(loop);
      },
    },
    // 11. Chai Reflex Tap
    {
      id: 'reflex', icon: '⚡', name: 'Chai Reflex Tap', cat: 'Speed', desc: 'Tap when cup turns green!',
      run(el) {
        let ready = false, t0 = 0, timer = null;
        el.innerHTML = `<button id="gPad" style="width:100%;height:180px;border-radius:16px;border:none;background:var(--surface-raised);color:#fff;font-size:18px;font-weight:800;cursor:pointer;">Wait for GREEN...</button>`;
        const pad = el.querySelector('#gPad');
        timer = setTimeout(() => { ready = true; t0 = performance.now(); pad.style.background = '#10b981'; pad.textContent = 'SERVE NOW! TAP!'; }, 1200 + rand(2200));
        pad.onclick = () => {
          if (!ready) { clearTimeout(timer); pad.style.background = '#ef4444'; pad.textContent = 'Too early!'; finishBanner(el, 'reflex', 5); return; }
          const ms = Math.round(performance.now() - t0);
          pad.textContent = `⚡ ${ms} ms!`;
          finishBanner(el, 'reflex', Math.max(10, Math.round(120 - ms / 8)));
        };
        return () => clearTimeout(timer);
      },
    },
    // 12. Emoji Odd-One-Out
    {
      id: 'odd', icon: '🎯', name: 'Odd Dish Out', cat: 'Speed', desc: 'Find the 1 different dish fast',
      run(el) {
        const pairs = [['🍕','🍔'],['🍛','🍲'],['🍩','🍪'],['☕','🍵'],['🥟','🌮'],['🍎','🍅']];
        let rd = 0, sc = 0;
        const next = () => {
          if (rd >= 5) { finishBanner(el, 'odd', sc); return; }
          const [a, b] = pick(pairs);
          const oddIdx = rand(16);
          el.innerHTML = `<div class="subtle" style="margin-bottom:8px;">Round ${rd+1}/5 • Score: ${sc}</div><div style="display:grid;grid-template-columns:repeat(4,1fr);gap:8px;max-width:260px;margin:0 auto;">${Array.from({length:16},(_,i)=>`<button data-i="${i}" style="height:52px;font-size:24px;border-radius:10px;border:1px solid var(--border);background:var(--surface);cursor:pointer;">${i===oddIdx?b:a}</button>`).join('')}</div>`;
          el.querySelectorAll('[data-i]').forEach(btn => btn.onclick = () => { if (Number(btn.dataset.i) === oddIdx) sc += 20; rd++; next(); });
        };
        next();
      },
    },
    // 13. Bill Math Blitz
    {
      id: 'math', icon: '🔢', name: 'Bill Math Blitz', cat: 'Quiz', desc: 'Quick food bill mental math',
      run(el) {
        let rd = 0, sc = 0;
        const next = () => {
          if (rd >= 5) { finishBanner(el, 'math', sc); return; }
          const a = 40 + rand(120), b = 15 + rand(80), ans = a + b;
          const opts = [ans, ans + 10, ans - 10, ans + 20].sort(() => Math.random() - 0.5);
          el.innerHTML = `<div class="subtle">Q${rd+1}/5 • Score: ${sc}</div><div style="font-size:24px;font-weight:800;text-align:center;margin:14px 0;">₹${a} + ₹${b} = ?</div><div style="display:grid;grid-template-columns:1fr 1fr;gap:8px;">${opts.map(v => `<button data-v="${v}" style="${btnCss}padding:12px;">₹${v}</button>`).join('')}</div>`;
          el.querySelectorAll('[data-v]').forEach(bt => bt.onclick = () => { if (Number(bt.dataset.v) === ans) sc += 20; rd++; next(); });
        };
        next();
      },
    },
    // 14. Burger Stacker
    {
      id: 'stack', icon: '🍔', name: 'Burger Stacker', cat: 'Arcade', desc: 'Tap to drop patties in line!',
      run(el) {
        let layers = [{ x: 90, w: 100 }], curX = 0, dir = 3.2, sc = 0;
        el.innerHTML = `<div style="font-weight:700;margin-bottom:6px;" id="gS">Height: 0 (Tap to drop!)</div><canvas id="gC" width="280" height="200" style="display:block;margin:0 auto;background:#0a0f1a;border:1px solid var(--border);border-radius:12px;cursor:pointer;"></canvas>`;
        const cv = el.querySelector('#gC'), ctx = cv.getContext('2d');
        const loop = setInterval(() => {
          const top = layers[layers.length - 1];
          curX += dir;
          if (curX < 0 || curX + top.w > 280) dir = -dir;
          ctx.clearRect(0, 0, 280, 200);
          layers.slice(-9).forEach((l, i) => { ctx.fillStyle = i % 2 === 0 ? '#f59e0b' : '#92400e'; ctx.fillRect(l.x, 180 - i * 16, l.w, 13); });
          ctx.fillStyle = '#10b981'; ctx.fillRect(curX, 180 - Math.min(9, layers.length) * 16, top.w, 13);
        }, 20);
        cv.onpointerdown = () => {
          const top = layers[layers.length - 1];
          const overlap = Math.min(curX + top.w, top.x + top.w) - Math.max(curX, top.x);
          if (overlap < 8) { clearInterval(loop); finishBanner(el, 'stack', sc); return; }
          layers.push({ x: Math.max(curX, top.x), w: overlap });
          sc += 15; el.querySelector('#gS').textContent = `Height: ${layers.length - 1}`;
        };
        return () => clearInterval(loop);
      },
    },
    // 15. Masala Simon Says
    {
      id: 'simon', icon: '🎨', name: 'Masala Simon Says', cat: 'Puzzle', desc: 'Repeat the glowing spice pattern',
      run(el) {
        const cols = ['#ef4444', '#f59e0b', '#10b981', 'var(--accent)'];
        let seq = [], user = [], lock = true;
        el.innerHTML = `<div id="gSt" class="subtle" style="margin-bottom:8px;">Watch closely...</div><div style="display:grid;grid-template-columns:1fr 1fr;gap:10px;max-width:220px;margin:0 auto;">${cols.map((c,i)=>`<button data-i="${i}" style="height:74px;border-radius:14px;border:none;background:${c};opacity:0.45;cursor:pointer;transition:opacity .15s;"></button>`).join('')}</div>`;
        const btns = Array.from(el.querySelectorAll('[data-i]'));
        const flash = (idx) => { btns[idx].style.opacity = '1'; setTimeout(() => { btns[idx].style.opacity = '0.45'; }, 320); };
        const playSeq = () => {
          lock = true; user = []; seq.push(rand(4));
          el.querySelector('#gSt').textContent = `Round ${seq.length} — Watch!`;
          seq.forEach((v, k) => setTimeout(() => flash(v), 520 * (k + 1)));
          setTimeout(() => { lock = false; el.querySelector('#gSt').textContent = 'Your turn!'; }, 520 * (seq.length + 1));
        };
        btns.forEach((b, i) => b.onclick = () => {
          if (lock) return;
          flash(i); user.push(i);
          if (user[user.length - 1] !== seq[user.length - 1]) { finishBanner(el, 'simon', (seq.length - 1) * 20); return; }
          if (user.length === seq.length) setTimeout(playSeq, 500);
        });
        playSeq();
      },
    },
    // 16. 2048 Food Merge
    {
      id: 'merge', icon: '👑', name: 'Food Merge 2048', cat: 'Puzzle', desc: 'Slide & merge identical dishes',
      run(el) {
        const em = { 0:'', 2:'☕', 4:'🥟', 8:'🍔', 16:'🍕', 32:'🍛', 64:'👑', 128:'🌟' };
        let grid = Array(16).fill(0), sc = 0;
        const spawn = () => { const z = grid.map((v,i)=>v===0?i:-1).filter(i=>i>=0); if (z.length) grid[pick(z)] = 2; };
        const slide = (arr) => {
          let f = arr.filter(x => x);
          for (let i = 0; i < f.length - 1; i++) if (f[i] === f[i + 1]) { f[i] *= 2; sc += f[i]; f.splice(i + 1, 1); }
          while (f.length < 4) f.push(0); return f;
        };
        const move = (d) => {
          for (let r = 0; r < 4; r++) {
            let line = d === 'L' || d === 'R' ? grid.slice(r*4, r*4+4) : [grid[r], grid[r+4], grid[r+8], grid[r+12]];
            if (d === 'R' || d === 'D') line.reverse();
            line = slide(line);
            if (d === 'R' || d === 'D') line.reverse();
            for (let c = 0; c < 4; c++) { if (d === 'L' || d === 'R') grid[r*4+c] = line[c]; else grid[r+c*4] = line[c]; }
          }
          spawn(); draw();
        };
        el.innerHTML = `<div id="gS" style="font-weight:700;margin-bottom:6px;">Score: 0</div><div id="gG" style="display:grid;grid-template-columns:repeat(4,1fr);gap:6px;max-width:240px;margin:0 auto;"></div><div style="display:flex;gap:6px;justify-content:center;margin-top:8px;">${['L','U','D','R'].map(d=>`<button data-m="${d}" style="${btnCss}">${d==='L'?'◀':d==='R'?'▶':d==='U'?'▲':'▼'}</button>`).join('')}<button id="gEnd" style="${btnCss}">Claim XP</button></div>`;
        const draw = () => {
          el.querySelector('#gS').textContent = `Score: ${sc}`;
          el.querySelector('#gG').innerHTML = grid.map(v => `<div style="height:52px;border-radius:10px;display:grid;place-items:center;font-size:22px;background:${v?'var(--surface)':'#0a0f1a'};border:1px solid var(--border);">${em[v]||v}</div>`).join('');
        };
        el.querySelectorAll('[data-m]').forEach(b => b.onclick = () => move(b.dataset.m));
        el.querySelector('#gEnd').onclick = () => finishBanner(el, 'merge', sc);
        spawn(); spawn(); draw();
      },
    },
    // 17. Chilli Minesweeper
    {
      id: 'mines', icon: '💣', name: 'Chilli Minesweeper', cat: 'Puzzle', desc: 'Open safe plates, dodge chillies!',
      run(el) {
        const bombSet = new Set(); while (bombSet.size < 4) bombSet.add(rand(25));
        let opened = 0, over = false;
        el.innerHTML = `<div id="gS" class="subtle" style="margin-bottom:8px;">Safe plates: 0/21 (4 🌶 hidden)</div><div style="display:grid;grid-template-columns:repeat(5,1fr);gap:6px;max-width:250px;margin:0 auto;">${Array.from({length:25},(_,i)=>`<button data-i="${i}" style="height:44px;font-size:18px;border-radius:10px;border:1px solid var(--border);background:var(--surface);cursor:pointer;">🍽</button>`).join('')}</div>`;
        el.querySelectorAll('[data-i]').forEach(b => b.onclick = () => {
          if (over || b.dataset.o) return;
          const idx = Number(b.dataset.i); b.dataset.o = '1';
          if (bombSet.has(idx)) { over = true; b.textContent = '🌶'; b.style.background = '#7f1d1d'; finishBanner(el, 'mines', opened * 5); }
          else { opened++; b.textContent = '✅'; b.style.background = 'rgba(16,185,129,0.22)'; el.querySelector('#gS').textContent = `Safe plates: ${opened}/21`; if (opened === 21) { over = true; finishBanner(el, 'mines', 120); } }
        });
      },
    },
    // 18. Price Higher or Lower
    {
      id: 'pricehl', icon: '💰', name: 'Higher or Lower', cat: 'Quiz', desc: 'Guess which dish costs more!',
      run(el) {
        const items = [['Masala Dosa',80],['Chicken Biryani',190],['Filter Coffee',35],['Margherita Pizza',220],['Idli Vada',60],['Paneer Butter Masala',210],['Ragi Mudde',90],['Cold Coffee',110],['Gobi Manchurian',150],['Veg Burger',120]];
        let rd = 0, sc = 0;
        const next = () => {
          if (rd >= 5) { finishBanner(el, 'pricehl', sc); return; }
          const a = pick(items); let b = pick(items); while (b[0] === a[0]) b = pick(items);
          el.innerHTML = `<div class="subtle">Round ${rd+1}/5 • Score: ${sc}</div><div style="text-align:center;margin:12px 0;"><strong>${a[0]}</strong> = ₹${a[1]}<div class="subtle" style="margin:6px 0;">Is <strong>${b[0]}</strong> higher or lower?</div></div><div style="display:flex;gap:10px;justify-content:center;"><button id="gH" style="${primaryBtn}">▲ Higher</button><button id="gL" style="${btnCss}">▼ Lower</button></div>`;
          el.querySelector('#gH').onclick = () => { if (b[1] >= a[1]) sc += 20; rd++; next(); };
          el.querySelector('#gL').onclick = () => { if (b[1] <= a[1]) sc += 20; rd++; next(); };
        };
        next();
      },
    },
    // 19. Fast Order Typer
    {
      id: 'typer', icon: '⌨️', name: 'Fast Order Typer', cat: 'Speed', desc: 'Type 4 dish names quickly!',
      run(el) {
        const list = ['masala dosa', 'chicken biryani', 'ragi mudde', 'filter coffee', 'gobi manchurian', 'veg pizza'];
        let i = 0, t0 = performance.now();
        const show = () => {
          if (i >= 4) { const s = Math.max(10, Math.round(120 - (performance.now() - t0) / 300)); finishBanner(el, 'typer', s); return; }
          const target = list[rand(list.length)];
          el.innerHTML = `<div class="subtle">${i+1}/4 — Type exactly:</div><div style="font-size:20px;font-weight:800;color:var(--price);margin:10px 0;text-align:center;">${target}</div><input id="gIn" placeholder="Type here..." style="width:100%;padding:10px;border-radius:10px;border:1px solid var(--border);background:var(--bg);color:var(--text);" />`;
          const inp = el.querySelector('#gIn'); inp.focus();
          inp.oninput = () => { if (inp.value.trim().toLowerCase() === target) { i++; show(); } };
        };
        show();
      },
    },
    // 20. Juice Slot Machine
    {
      id: 'slots', icon: '🎰', name: 'Juice Jackpot Slots', cat: 'Luck', desc: 'Match 3 drinks for huge coins!',
      run(el) {
        const syms = ['🥭', '🍓', '🍋', '🍉', '☕'];
        el.innerHTML = `<div style="display:flex;justify-content:center;gap:12px;font-size:44px;margin:16px 0;" id="gRl"><span>🥭</span><span>🍋</span><span>🍓</span></div><div style="text-align:center;"><button id="gSp" style="${primaryBtn}">Pull Lever</button><div id="gMsg" class="subtle" style="margin-top:8px;"></div></div>`;
        el.querySelector('#gSp').onclick = () => {
          const r = [pick(syms), pick(syms), pick(syms)];
          el.querySelector('#gRl').innerHTML = r.map(x => `<span>${x}</span>`).join('');
          const pts = r[0] === r[1] && r[1] === r[2] ? 100 : (r[0] === r[1] || r[1] === r[2] || r[0] === r[2] ? 30 : 10);
          el.querySelector('#gMsg').textContent = pts === 100 ? '🎉 JACKPOT! +100 pts!' : (pts === 30 ? 'Nice Pair! +30 pts' : 'Spin again!');
          award('slots', pts, pts / 2, pts / 2);
        };
      },
    },
    // 21. Rapid Tap Chef Sprint
    {
      id: 'sprint', icon: '🥢', name: 'Chef Tap Sprint', cat: 'Speed', desc: 'Tap as fast as you can (10s)',
      run(el) {
        let count = 0, time = 10, started = false, tm = null;
        el.innerHTML = `<div style="text-align:center;"><div id="gT" class="subtle">10s • Tap to start!</div><button id="gTap" style="width:160px;height:160px;border-radius:50%;margin:12px auto;display:grid;place-items:center;border:none;background:linear-gradient(145deg,var(--accent),var(--accent-end));color:var(--accent-text);font-size:28px;font-weight:800;cursor:pointer;">TAP!</button></div>`;
        el.querySelector('#gTap').onclick = () => {
          if (!started) {
            started = true;
            tm = setInterval(() => { time--; el.querySelector('#gT').textContent = `${time}s left`; if (time <= 0) { clearInterval(tm); el.querySelector('#gTap').disabled = true; finishBanner(el, 'sprint', count, 'taps'); } }, 1000);
          }
          count++; el.querySelector('#gTap').textContent = String(count);
        };
        return () => clearInterval(tm);
      },
    },
    // 22. Sliding 8-Puzzle
    {
      id: 'slide8', icon: '🧩', name: 'Sliding Kitchen 8', cat: 'Puzzle', desc: 'Arrange dishes 1–8 in order',
      run(el) {
        let tiles = [1, 2, 3, 4, 5, 6, 8, 0, 7];
        const draw = () => {
          el.innerHTML = `<div class="subtle" style="margin-bottom:8px;">Tap a tile next to the empty slot!</div><div style="display:grid;grid-template-columns:repeat(3,1fr);gap:8px;max-width:210px;margin:0 auto;">${tiles.map((t,i)=>`<button data-i="${i}" style="height:60px;font-size:20px;font-weight:800;border-radius:12px;border:1px solid var(--border);background:${t?'var(--surface)':'transparent'};color:var(--text);cursor:pointer;">${t||''}</button>`).join('')}</div>`;
          el.querySelectorAll('[data-i]').forEach(b => b.onclick = () => {
            const i = Number(b.dataset.i), z = tiles.indexOf(0);
            const r1 = Math.floor(i/3), c1 = i%3, r2 = Math.floor(z/3), c2 = z%3;
            if (Math.abs(r1-r2)+Math.abs(c1-c2) === 1) { [tiles[i], tiles[z]] = [tiles[z], tiles[i]]; draw(); if (tiles.join('') === '123456780') finishBanner(el, 'slide8', 80); }
          });
        };
        draw();
      },
    },
    // 23. Guess the Dish (Hangman)
    {
      id: 'hangman', icon: '🍗', name: 'Guess the Dish', cat: 'Word', desc: 'Guess letters before 6 misses',
      run(el) {
        const words = ['BIRYANI', 'IDLI', 'DOSA', 'PAROTTA', 'MUDDE', 'SAMOSA', 'PIZZA', 'BURGER', 'HALWA'];
        const word = pick(words), guessed = new Set(); let misses = 0;
        const draw = () => {
          const masked = word.split('').map(ch => guessed.has(ch) ? ch : '_').join(' ');
          el.innerHTML = `<div class="subtle">Misses: ${misses}/6</div><div style="font-size:26px;font-weight:800;letter-spacing:5px;text-align:center;margin:14px 0;">${masked}</div><div style="display:flex;flex-wrap:wrap;gap:5px;justify-content:center;">${'ABCDEFGHIJKLMNOPQRSTUVWXYZ'.split('').map(ch=>`<button data-c="${ch}" ${guessed.has(ch)?'disabled':''} style="width:30px;height:30px;border-radius:8px;border:1px solid var(--border);background:var(--surface);color:var(--text);font-size:11px;font-weight:700;cursor:pointer;opacity:${guessed.has(ch)?'0.35':'1'};">${ch}</button>`).join('')}</div>`;
          el.querySelectorAll('[data-c]').forEach(b => b.onclick = () => {
            const c = b.dataset.c; guessed.add(c);
            if (!word.includes(c)) misses++;
            draw();
            if (!word.split('').some(ch => !guessed.has(ch))) finishBanner(el, 'hangman', Math.max(20, 90 - misses * 10));
            else if (misses >= 6) finishBanner(el, 'hangman', 10);
          });
        };
        draw();
      },
    },
    // 24. Veg vs Non-Veg Sort Blitz
    {
      id: 'vegsort', icon: '🥗', name: 'Veg vs Non-Veg Sort', cat: 'Speed', desc: 'Sort 8 dishes rapidly!',
      run(el) {
        const list = [['Ragi Mudde',1],['Chicken Biryani',0],['Masala Dosa',1],['Mutton Curry',0],['Idli Vada',1],['Fish Fry',0],['Paneer Tikka',1],['Egg Roll',0],['Jolada Rotti',1],['Kori Rotti',0]];
        let i = 0, sc = 0;
        const next = () => {
          if (i >= 6) { finishBanner(el, 'vegsort', sc); return; }
          const [name, isVeg] = list[rand(list.length)];
          el.innerHTML = `<div class="subtle">${i+1}/6 • Score: ${sc}</div><div style="font-size:20px;font-weight:800;text-align:center;margin:16px 0;">${name}</div><div style="display:flex;gap:10px;"><button id="gV" style="flex:1;padding:12px;border-radius:12px;border:none;background:#10b981;color:#fff;font-weight:800;cursor:pointer;">🥗 VEG</button><button id="gN" style="flex:1;padding:12px;border-radius:12px;border:none;background:#ef4444;color:#fff;font-weight:800;cursor:pointer;">🍗 NON-VEG</button></div>`;
          el.querySelector('#gV').onclick = () => { if (isVeg) sc += 20; i++; next(); };
          el.querySelector('#gN').onclick = () => { if (!isVeg) sc += 20; i++; next(); };
        };
        next();
      },
    },
    // 25. Spice Meter Hold
    {
      id: 'spice', icon: '🔥', name: 'Spice Meter Stop', cat: 'Arcade', desc: 'Stop meter inside Golden Zone!',
      run(el) {
        let pos = 0, dir = 3.6;
        el.innerHTML = `<div class="subtle" style="margin-bottom:8px;">Tap STOP inside the green Chef Zone (45–65%)!</div><div style="position:relative;height:28px;border-radius:999px;background:#0a0f1a;border:1px solid var(--border);overflow:hidden;"><div style="position:absolute;left:45%;width:20%;height:100%;background:rgba(16,185,129,0.4);"></div><div id="gInd" style="position:absolute;left:0;width:8px;height:100%;background:#f59e0b;"></div></div><div style="text-align:center;margin-top:12px;"><button id="gStop" style="${primaryBtn}">STOP!</button></div>`;
        const loop = setInterval(() => { pos += dir; if (pos >= 97 || pos <= 0) dir = -dir; el.querySelector('#gInd').style.left = `${pos}%`; }, 20);
        el.querySelector('#gStop').onclick = () => { clearInterval(loop); const diff = Math.abs(pos - 55); finishBanner(el, 'spice', Math.max(10, Math.round(100 - diff * 2))); };
        return () => clearInterval(loop);
      },
    },
    // 26. Dice Thali Roller
    {
      id: 'dice', icon: '🎲', name: 'Dice Thali Roller', cat: 'Luck', desc: 'Roll high sums for bonus coins',
      run(el) {
        const faces = ['⚀','⚁','⚂','⚃','⚄','⚅'];
        el.innerHTML = `<div style="text-align:center;padding:12px 0;"><div id="gD" style="font-size:52px;">⚀ ⚀</div><button id="gR" style="${primaryBtn}margin-top:10px;">Roll Dice!</button></div>`;
        el.querySelector('#gR').onclick = () => {
          const a = rand(6), b = rand(6);
          el.querySelector('#gD').textContent = `${faces[a]} ${faces[b]}`;
          finishBanner(el, 'dice', (a + b + 2) * 5);
        };
      },
    },
    // 27. Cup Shuffle (Shell Game)
    {
      id: 'cups', icon: '🥤', name: 'Find the Laddu', cat: 'Puzzle', desc: 'Pick the bowl hiding the Laddu',
      run(el) {
        const hide = rand(3);
        el.innerHTML = `<div class="subtle" style="text-align:center;margin-bottom:10px;">One bowl hides a golden Laddu 🟡! Pick wisely:</div><div style="display:flex;justify-content:center;gap:14px;">${[0,1,2].map(i=>`<button data-i="${i}" style="width:76px;height:76px;font-size:36px;border-radius:16px;border:1px solid var(--border);background:var(--surface);cursor:pointer;">🥣</button>`).join('')}</div>`;
        el.querySelectorAll('[data-i]').forEach(b => b.onclick = () => {
          const ok = Number(b.dataset.i) === hide;
          el.querySelectorAll('[data-i]').forEach((x, idx) => { x.textContent = idx === hide ? '🟡' : '❌'; });
          finishBanner(el, 'cups', ok ? 60 : 10);
        });
      },
    },
    // 28. Coin Flip Treat
    {
      id: 'coin', icon: '🪙', name: 'Dosa or Idli Flip', cat: 'Luck', desc: 'Call Heads/Tails to win coins',
      run(el) {
        el.innerHTML = `<div style="text-align:center;padding:12px 0;"><div id="gCoin" style="font-size:48px;margin-bottom:10px;">🪙</div><div style="display:flex;gap:10px;justify-content:center;"><button id="gH" style="${primaryBtn}">🥞 Dosa (Heads)</button><button id="gT" style="${btnCss}">🥟 Idli (Tails)</button></div></div>`;
        const play = (choice) => {
          const res = rand(2);
          el.querySelector('#gCoin').textContent = res === 0 ? '🥞' : '🥟';
          finishBanner(el, 'coin', choice === res ? 50 : 10);
        };
        el.querySelector('#gH').onclick = () => play(0);
        el.querySelector('#gT').onclick = () => play(1);
      },
    },
    // 29. Cut the Cake
    {
      id: 'cake', icon: '🍰', name: 'Slice the Cake', cat: 'Arcade', desc: 'Hit exact center (50%) slice!',
      run(el) {
        let x = 0, d = 3.2;
        el.innerHTML = `<div class="subtle" style="text-align:center;margin-bottom:8px;">Tap SLICE when the knife hits the center candle!</div><div style="position:relative;height:66px;border-radius:14px;background:linear-gradient(90deg,#78350f,#f59e0b 48%,#fbbf24 50%,#f59e0b 52%,#78350f);overflow:hidden;"><div style="position:absolute;left:50%;top:0;font-size:20px;transform:translateX(-50%);">🕯️</div><div id="gK" style="position:absolute;left:0;top:0;width:5px;height:100%;background:#fff;box-shadow:0 0 10px #fff;"></div></div><div style="text-align:center;margin-top:12px;"><button id="gSl" style="${primaryBtn}">🔪 SLICE!</button></div>`;
        const loop = setInterval(() => { x += d; if (x >= 98 || x <= 0) d = -d; el.querySelector('#gK').style.left = `${x}%`; }, 20);
        el.querySelector('#gSl').onclick = () => { clearInterval(loop); finishBanner(el, 'cake', Math.max(10, Math.round(100 - Math.abs(x - 50) * 2.5))); };
        return () => clearInterval(loop);
      },
    },
    // 30. World Cuisine Matcher
    {
      id: 'world', icon: '🌍', name: 'World Cuisine Quiz', cat: 'Quiz', desc: 'Match dishes to their countries',
      run(el) {
        const qs = [
          ['Sushi originates from?', ['Japan', 'Italy', 'Mexico', 'India'], 0],
          ['Tacos are traditional to?', ['Mexico', 'Japan', 'France', 'China'], 0],
          ['Margherita Pizza is from?', ['Italy', 'Thailand', 'USA', 'Korea'], 0],
          ['Pad Thai belongs to?', ['Thailand', 'India', 'Spain', 'Egypt'], 0],
          ['Neer Dosa is from?', ['Karnataka, India', 'Japan', 'Italy', 'Brazil'], 0],
        ];
        let i = 0, sc = 0;
        const show = () => {
          if (i >= qs.length) { finishBanner(el, 'world', sc); return; }
          const [q, opts, ans] = qs[i];
          el.innerHTML = `<div class="subtle">Q${i+1}/${qs.length} • Score: ${sc}</div><div style="font-size:15px;font-weight:700;margin:10px 0;">${q}</div><div style="display:grid;gap:7px;">${opts.map((o,k)=>`<button data-k="${k}" style="${btnCss}text-align:left;">${o}</button>`).join('')}</div>`;
          el.querySelectorAll('[data-k]').forEach(b => b.onclick = () => { if (Number(b.dataset.k) === ans) sc += 20; i++; show(); });
        };
        show();
      },
    },
  ];

  window.ARCADE30_GAMES = GAMES;

  window.openArcade30 = function openArcade30(orderDish = 'Your Order', etaMins = 25) {
    setCleanup(null);
    const existing = document.getElementById('arcade30Overlay');
    if (existing) existing.remove();

    const overlay = document.createElement('div');
    overlay.id = 'arcade30Overlay';
    overlay.className = 'overlay show';
    overlay.style.alignItems = 'center';
    overlay.innerHTML = `
      <div class="sheet" style="max-width:860px;width:96vw;max-height:92dvh;display:flex;flex-direction:column;border-radius:22px;border:1px solid var(--border-strong);">
        <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;">
          <div>
            <h2 style="margin:0;">🎮 30-Game Food Arcade</h2>
            <div class="subtle">Playing while waiting for ${orderDish} (~${etaMins} mins) • Total: <strong>${GAMES.length} Games</strong></div>
          </div>
          <button type="button" class="icon-btn" id="a30Close" style="border:1px solid var(--border);">✕</button>
        </div>
        <div id="a30StatsBar" style="display:flex;flex-wrap:wrap;gap:6px;align-items:center;margin:8px 0;">${renderStatsHtml()}</div>
        <div id="a30Controls" style="display:flex;gap:6px;flex-wrap:wrap;align-items:center;margin-bottom:8px;">
          <input id="a30Search" placeholder="Search 30 games (snake, quiz, spin...)" style="flex:1;min-width:160px;margin:0;padding:8px 11px;font-size:12.5px;" />
          <div id="a30Cats" style="display:flex;gap:5px;flex-wrap:wrap;"></div>
        </div>
        <div id="a30Body" style="overflow-y:auto;flex:1;padding-right:2px;"></div>
      </div>
    `;
    document.body.appendChild(overlay);

    const closeAll = () => { setCleanup(null); overlay.remove(); };
    overlay.onclick = (e) => { if (e.target === overlay) closeAll(); };
    overlay.querySelector('#a30Close').onclick = closeAll;

    const cats = ['All', 'Arcade', 'Puzzle', 'Speed', 'Quiz', 'Word', 'Luck'];
    let curCat = 'All';
    const bodyEl = overlay.querySelector('#a30Body');
    const catsEl = overlay.querySelector('#a30Cats');
    const searchEl = overlay.querySelector('#a30Search');

    function drawCats() {
      catsEl.innerHTML = cats.map(c => `<button type="button" data-c="${c}" style="padding:5px 10px;border-radius:999px;font-size:11px;font-weight:700;cursor:pointer;border:1px solid ${c===curCat?'var(--accent)':'var(--border)'};background:${c===curCat?'var(--accent-soft)':'var(--surface-soft)'};color:${c===curCat?'var(--price)':'var(--muted)'};">${c}</button>`).join('');
      catsEl.querySelectorAll('[data-c]').forEach(b => b.onclick = () => { curCat = b.dataset.c; drawCats(); drawGrid(); });
    }

    function launchGame(g) {
      setCleanup(null);
      overlay.querySelector('#a30Controls').style.display = 'none';
      bodyEl.innerHTML = `
        <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:10px;">
          <button type="button" id="a30Back" style="${btnCss}">← All 30 Games</button>
          <strong style="font-size:15px;">${g.icon} ${g.name}</strong>
          <button type="button" id="a30Restart" style="${btnCss}">↻ Replay</button>
        </div>
        <div id="a30Stage" class="order-item" style="padding:14px;"></div>
      `;
      bodyEl.querySelector('#a30Back').onclick = () => { setCleanup(null); overlay.querySelector('#a30Controls').style.display = 'flex'; drawGrid(); };
      bodyEl.querySelector('#a30Restart').onclick = () => launchGame(g);
      const cleanup = g.run(bodyEl.querySelector('#a30Stage'));
      setCleanup(cleanup);
    }

    function drawGrid() {
      const q = searchEl.value.trim().toLowerCase();
      const st = loadStats();
      const list = GAMES.filter(g => (curCat === 'All' || g.cat === curCat) && (!q || g.name.toLowerCase().includes(q) || g.desc.toLowerCase().includes(q) || g.cat.toLowerCase().includes(q)));
      bodyEl.innerHTML = `<div style="display:grid;grid-template-columns:repeat(auto-fill,minmax(160px,1fr));gap:9px;">
        ${list.map(g => `
          <button type="button" data-gid="${g.id}" style="text-align:left;padding:12px;border-radius:14px;border:1px solid var(--border);background:var(--card-bg);color:var(--text);cursor:pointer;display:flex;flex-direction:column;gap:4px;transition:transform .15s,border-color .15s;">
            <div style="display:flex;justify-content:space-between;align-items:center;">
              <span style="font-size:24px;">${g.icon}</span>
              <span class="subtle" style="font-size:10px;border:1px solid var(--border);padding:2px 6px;border-radius:999px;">${g.cat}</span>
            </div>
            <strong style="font-size:13px;margin-top:2px;">${g.name}</strong>
            <span class="subtle" style="font-size:11px;line-height:1.3;">${g.desc}</span>
            ${st.best[g.id] ? `<span style="font-size:10.5px;color:var(--price);font-weight:700;margin-top:2px;">🏆 Best: ${st.best[g.id]}</span>` : ''}
          </button>
        `).join('')}
      </div>`;
      bodyEl.querySelectorAll('[data-gid]').forEach(btn => {
        btn.onclick = () => {
          const g = GAMES.find(x => x.id === btn.dataset.gid);
          if (g) launchGame(g);
        };
      });
    }

    searchEl.oninput = drawGrid;
    drawCats();
    drawGrid();
  };
})();
