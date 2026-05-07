// ===== NexusAI Agent Platform - Main JavaScript =====

// ===== Particle Background =====
(function initParticles() {
    const canvas = document.getElementById('particleCanvas');
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    let particles = [];
    const PARTICLE_COUNT = 80;
    const CONNECTION_DIST = 150;

    function resize() {
        canvas.width = window.innerWidth;
        canvas.height = window.innerHeight;
    }
    resize();
    window.addEventListener('resize', resize);

    class Particle {
        constructor() {
            this.reset();
        }
        reset() {
            this.x = Math.random() * canvas.width;
            this.y = Math.random() * canvas.height;
            this.vx = (Math.random() - 0.5) * 0.4;
            this.vy = (Math.random() - 0.5) * 0.4;
            this.radius = Math.random() * 2 + 0.5;
            this.opacity = Math.random() * 0.4 + 0.1;
        }
        update() {
            this.x += this.vx;
            this.y += this.vy;
            if (this.x < 0 || this.x > canvas.width) this.vx *= -1;
            if (this.y < 0 || this.y > canvas.height) this.vy *= -1;
        }
        draw() {
            ctx.beginPath();
            ctx.arc(this.x, this.y, this.radius, 0, Math.PI * 2);
            ctx.fillStyle = `rgba(99, 102, 241, ${this.opacity})`;
            ctx.fill();
        }
    }

    for (let i = 0; i < PARTICLE_COUNT; i++) {
        particles.push(new Particle());
    }

    function drawConnections() {
        for (let i = 0; i < particles.length; i++) {
            for (let j = i + 1; j < particles.length; j++) {
                const dx = particles[i].x - particles[j].x;
                const dy = particles[i].y - particles[j].y;
                const dist = Math.sqrt(dx * dx + dy * dy);
                if (dist < CONNECTION_DIST) {
                    const alpha = (1 - dist / CONNECTION_DIST) * 0.15;
                    ctx.beginPath();
                    ctx.moveTo(particles[i].x, particles[i].y);
                    ctx.lineTo(particles[j].x, particles[j].y);
                    ctx.strokeStyle = `rgba(99, 102, 241, ${alpha})`;
                    ctx.lineWidth = 0.5;
                    ctx.stroke();
                }
            }
        }
    }

    function animate() {
        ctx.clearRect(0, 0, canvas.width, canvas.height);
        particles.forEach(p => { p.update(); p.draw(); });
        drawConnections();
        requestAnimationFrame(animate);
    }
    animate();
})();

// ===== Smooth Scrolling & Nav Active State =====
document.querySelectorAll('.nav-link').forEach(link => {
    link.addEventListener('click', function (e) {
        e.preventDefault();
        const targetId = this.getAttribute('href');
        const target = document.querySelector(targetId);
        if (target) {
            target.scrollIntoView({ behavior: 'smooth', block: 'start' });
        }
        document.querySelectorAll('.nav-link').forEach(l => l.classList.remove('active'));
        this.classList.add('active');
    });
});

// Update active nav on scroll
window.addEventListener('scroll', () => {
    const sections = document.querySelectorAll('section[id]');
    let current = '';
    sections.forEach(section => {
        const top = section.offsetTop - 100;
        if (window.scrollY >= top) {
            current = section.getAttribute('id');
        }
    });
    document.querySelectorAll('.nav-link').forEach(link => {
        link.classList.remove('active');
        if (link.getAttribute('href') === '#' + current) {
            link.classList.add('active');
        }
    });
});

// ===== Live Token Counter Animation =====
(function animateTokenCount() {
    const el = document.getElementById('liveTokenCount');
    if (!el) return;
    let current = 1247856329;
    setInterval(() => {
        current += Math.floor(Math.random() * 150) + 50;
        el.textContent = current.toLocaleString();
    }, 2000);
})();

// ===== Daily Token Counter =====
(function animateDailyTokens() {
    const el = document.getElementById('dailyTokens');
    if (!el) return;
    let current = 12847632;
    setInterval(() => {
        current += Math.floor(Math.random() * 20) + 5;
        el.textContent = current.toLocaleString();
    }, 3000);
})();

// ===== ECharts - Token Trend =====
(function initTokenTrend() {
    const dom = document.getElementById('tokenTrendChart');
    if (!dom) return;
    const chart = echarts.init(dom);

    const days = [];
    const tokenData = [];
    const baseDate = new Date(2026, 3, 1); // April 2026
    for (let i = 0; i < 30; i++) {
        const d = new Date(baseDate);
        d.setDate(d.getDate() + i);
        days.push(`${d.getMonth() + 1}/${d.getDate()}`);
        // Simulate growing trend with some variance
        const base = 8000000 + i * 160000;
        const variance = (Math.random() - 0.5) * 3000000;
        tokenData.push(Math.round(base + variance));
    }

    const option = {
        backgroundColor: 'transparent',
        tooltip: {
            trigger: 'axis',
            backgroundColor: 'rgba(21, 28, 46, 0.95)',
            borderColor: '#1e293b',
            textStyle: { color: '#f1f5f9', fontSize: 12 },
            formatter: function (params) {
                const val = params[0];
                return `${val.axisValue}<br/>Token 消耗: <b>${(val.value / 1000000).toFixed(2)}M</b>`;
            }
        },
        grid: { top: 20, right: 20, bottom: 30, left: 60 },
        xAxis: {
            type: 'category',
            data: days,
            axisLine: { lineStyle: { color: '#1e293b' } },
            axisLabel: { color: '#64748b', fontSize: 11 },
            axisTick: { show: false }
        },
        yAxis: {
            type: 'value',
            axisLine: { show: false },
            axisLabel: {
                color: '#64748b',
                fontSize: 11,
                formatter: val => (val / 1000000).toFixed(0) + 'M'
            },
            splitLine: { lineStyle: { color: '#1e293b', type: 'dashed' } }
        },
        series: [{
            type: 'line',
            data: tokenData,
            smooth: true,
            symbol: 'circle',
            symbolSize: 6,
            lineStyle: {
                width: 3,
                color: new echarts.graphic.LinearGradient(0, 0, 1, 0, [
                    { offset: 0, color: '#6366f1' },
                    { offset: 1, color: '#06b6d4' }
                ])
            },
            itemStyle: { color: '#6366f1' },
            areaStyle: {
                color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
                    { offset: 0, color: 'rgba(99, 102, 241, 0.25)' },
                    { offset: 1, color: 'rgba(99, 102, 241, 0)' }
                ])
            }
        }]
    };
    chart.setOption(option);
    window.addEventListener('resize', () => chart.resize());
})();

// ===== ECharts - Agent Distribution Pie =====
(function initAgentDist() {
    const dom = document.getElementById('agentDistChart');
    if (!dom) return;
    const chart = echarts.init(dom);

    const option = {
        backgroundColor: 'transparent',
        tooltip: {
            trigger: 'item',
            backgroundColor: 'rgba(21, 28, 46, 0.95)',
            borderColor: '#1e293b',
            textStyle: { color: '#f1f5f9', fontSize: 12 }
        },
        series: [{
            type: 'pie',
            radius: ['45%', '72%'],
            center: ['50%', '50%'],
            avoidLabelOverlap: true,
            itemStyle: { borderRadius: 6, borderColor: '#151c2e', borderWidth: 3 },
            label: {
                color: '#94a3b8',
                fontSize: 11,
                formatter: '{b}\n{d}%'
            },
            labelLine: { lineStyle: { color: '#1e293b' } },
            data: [
                { value: 28, name: '代码重构', itemStyle: { color: '#6366f1' } },
                { value: 22, name: '安全审计', itemStyle: { color: '#06b6d4' } },
                { value: 18, name: '测试编排', itemStyle: { color: '#10b981' } },
                { value: 15, name: '代码审查', itemStyle: { color: '#f59e0b' } },
                { value: 9, name: '文档生成', itemStyle: { color: '#8b5cf6' } },
                { value: 8, name: '其他', itemStyle: { color: '#64748b' } }
            ]
        }]
    };
    chart.setOption(option);
    window.addEventListener('resize', () => chart.resize());
})();

// ===== ECharts - Task Type Bar =====
(function initTaskType() {
    const dom = document.getElementById('taskTypeChart');
    if (!dom) return;
    const chart = echarts.init(dom);

    const option = {
        backgroundColor: 'transparent',
        tooltip: {
            trigger: 'axis',
            backgroundColor: 'rgba(21, 28, 46, 0.95)',
            borderColor: '#1e293b',
            textStyle: { color: '#f1f5f9', fontSize: 12 }
        },
        grid: { top: 10, right: 15, bottom: 30, left: 90 },
        xAxis: {
            type: 'value',
            axisLine: { show: false },
            axisLabel: { color: '#64748b', fontSize: 11 },
            splitLine: { lineStyle: { color: '#1e293b', type: 'dashed' } }
        },
        yAxis: {
            type: 'category',
            data: ['文档生成', '性能优化', '架构评审', '依赖更新', '代码审查', '测试生成', '安全扫描', '代码重构'],
            axisLine: { lineStyle: { color: '#1e293b' } },
            axisLabel: { color: '#94a3b8', fontSize: 11 },
            axisTick: { show: false }
        },
        series: [{
            type: 'bar',
            data: [9, 12, 14, 16, 18, 21, 22, 28],
            barWidth: 14,
            itemStyle: {
                borderRadius: [0, 4, 4, 0],
                color: new echarts.graphic.LinearGradient(0, 0, 1, 0, [
                    { offset: 0, color: '#6366f1' },
                    { offset: 1, color: '#06b6d4' }
                ])
            }
        }]
    };
    chart.setOption(option);
    window.addEventListener('resize', () => chart.resize());
})();

// ===== ECharts - Collaboration Heatmap =====
(function initCollabHeatmap() {
    const dom = document.getElementById('collabHeatmap');
    if (!dom) return;
    const chart = echarts.init(dom);

    const agents = ['Architect', 'Refactor', 'Security', 'Test', 'Review', 'Doc', 'Perf', 'Data'];
    const data = [];
    for (let i = 0; i < agents.length; i++) {
        for (let j = 0; j < agents.length; j++) {
            const val = i === j ? 0 : Math.round(Math.random() * 100 + 10);
            data.push([j, i, val]);
        }
    }

    const option = {
        backgroundColor: 'transparent',
        tooltip: {
            position: 'top',
            backgroundColor: 'rgba(21, 28, 46, 0.95)',
            borderColor: '#1e293b',
            textStyle: { color: '#f1f5f9', fontSize: 12 },
            formatter: function (params) {
                return `${agents[params.value[0]]} ↔ ${agents[params.value[1]]}<br/>协作频次: <b>${params.value[2]}</b>`;
            }
        },
        grid: { top: 10, right: 10, bottom: 50, left: 70 },
        xAxis: {
            type: 'category',
            data: agents,
            axisLine: { lineStyle: { color: '#1e293b' } },
            axisLabel: { color: '#94a3b8', fontSize: 10, rotate: 30 },
            axisTick: { show: false },
            splitArea: { show: false }
        },
        yAxis: {
            type: 'category',
            data: agents,
            axisLine: { lineStyle: { color: '#1e293b' } },
            axisLabel: { color: '#94a3b8', fontSize: 10 },
            axisTick: { show: false },
            splitArea: { show: false }
        },
        visualMap: {
            min: 0,
            max: 120,
            calculable: false,
            orient: 'horizontal',
            left: 'center',
            bottom: 0,
            inRange: {
                color: ['#111827', '#1e1b4b', '#312e81', '#4338ca', '#6366f1', '#818cf8']
            },
            textStyle: { color: '#64748b', fontSize: 10 },
            itemWidth: 12,
            itemHeight: 100
        },
        series: [{
            type: 'heatmap',
            data: data,
            label: { show: false },
            emphasis: {
                itemStyle: { shadowBlur: 10, shadowColor: 'rgba(99, 102, 241, 0.5)' }
            }
        }]
    };
    chart.setOption(option);
    window.addEventListener('resize', () => chart.resize());
})();

// ===== ECharts - Quality Trend =====
(function initQualityTrend() {
    const dom = document.getElementById('qualityTrend');
    if (!dom) return;
    const chart = echarts.init(dom);

    const weeks = ['W1', 'W2', 'W3', 'W4', 'W5', 'W6', 'W7', 'W8', 'W9', 'W10', 'W11', 'W12'];

    const option = {
        backgroundColor: 'transparent',
        tooltip: {
            trigger: 'axis',
            backgroundColor: 'rgba(21, 28, 46, 0.95)',
            borderColor: '#1e293b',
            textStyle: { color: '#f1f5f9', fontSize: 12 }
        },
        legend: {
            data: ['代码质量', '测试覆盖率', '安全评分'],
            textStyle: { color: '#94a3b8', fontSize: 11 },
            top: 0,
            right: 0
        },
        grid: { top: 35, right: 15, bottom: 30, left: 40 },
        xAxis: {
            type: 'category',
            data: weeks,
            axisLine: { lineStyle: { color: '#1e293b' } },
            axisLabel: { color: '#64748b', fontSize: 11 },
            axisTick: { show: false }
        },
        yAxis: {
            type: 'value',
            min: 70,
            max: 100,
            axisLine: { show: false },
            axisLabel: { color: '#64748b', fontSize: 11, formatter: '{value}%' },
            splitLine: { lineStyle: { color: '#1e293b', type: 'dashed' } }
        },
        series: [
            {
                name: '代码质量',
                type: 'line',
                smooth: true,
                data: [82, 84, 86, 85, 88, 89, 91, 90, 92, 93, 94, 94],
                lineStyle: { color: '#6366f1', width: 2 },
                itemStyle: { color: '#6366f1' }
            },
            {
                name: '测试覆盖率',
                type: 'line',
                smooth: true,
                data: [74, 76, 78, 80, 81, 83, 85, 84, 86, 87, 87, 88],
                lineStyle: { color: '#10b981', width: 2 },
                itemStyle: { color: '#10b981' }
            },
            {
                name: '安全评分',
                type: 'line',
                smooth: true,
                data: [78, 79, 82, 84, 85, 87, 88, 89, 90, 91, 92, 93],
                lineStyle: { color: '#f59e0b', width: 2 },
                itemStyle: { color: '#f59e0b' }
            }
        ]
    };
    chart.setOption(option);
    window.addEventListener('resize', () => chart.resize());
})();

// ===== Filter Buttons =====
document.querySelectorAll('.filter-btn').forEach(btn => {
    btn.addEventListener('click', function () {
        document.querySelectorAll('.filter-btn').forEach(b => b.classList.remove('active'));
        this.classList.add('active');
    });
});

// ===== Agent Card Click Effect =====
document.querySelectorAll('.agent-card').forEach(card => {
    card.addEventListener('click', function () {
        this.style.transform = 'scale(0.98)';
        setTimeout(() => {
            this.style.transform = '';
        }, 150);
    });
});

// ===== Breakdown Bar Animation on Scroll =====
const observer = new IntersectionObserver((entries) => {
    entries.forEach(entry => {
        if (entry.isIntersecting) {
            entry.target.querySelectorAll('.bk-fill').forEach(bar => {
                const width = bar.style.width;
                bar.style.width = '0%';
                setTimeout(() => {
                    bar.style.width = width;
                }, 100);
            });
        }
    });
}, { threshold: 0.3 });

document.querySelectorAll('.token-breakdown').forEach(el => observer.observe(el));

console.log('NexusAI Agent Platform initialized successfully.');
