import * as THREE from 'https://cdn.jsdelivr.net/npm/three@0.155.0/build/three.module.js';

// Automatically determine API base URL
const getAPIBase = () => {
    const protocol = window.location.protocol;
    const hostname = window.location.hostname;
    const port = window.location.port;
    const baseURL = port ? `${protocol}//${hostname}:${port}` : `${protocol}//${hostname}`;
    return `${baseURL}/api`;
};
const API_BASE = getAPIBase();
console.log('API Base URL:', API_BASE);

const MAX_CLICKS = 10;
let pollingInterval = null;
const SHAPE_MAP = {
    square: 0,
    circle: 1,
    triangle: 2,
    diamond: 3
};

const VERTEX_SRC = `
void main() {
  gl_Position = vec4(position, 1.0);
}
`;

const FRAGMENT_SRC = `
precision highp float;

uniform vec3  uColor;
uniform vec2  uResolution;
uniform float uTime;
uniform float uPixelSize;
uniform float uScale;
uniform float uDensity;
uniform float uPixelJitter;
uniform int   uEnableRipples;
uniform float uRippleSpeed;
uniform float uRippleThickness;
uniform float uRippleIntensity;
uniform float uEdgeFade;
uniform int   uShapeType;
const int SHAPE_SQUARE   = 0;
const int SHAPE_CIRCLE   = 1;
const int SHAPE_TRIANGLE = 2;
const int SHAPE_DIAMOND  = 3;
const int   MAX_CLICKS = 10;
uniform vec2  uClickPos  [MAX_CLICKS];
uniform float uClickTimes[MAX_CLICKS];

out vec4 fragColor;

float Bayer2(vec2 a) {
  a = floor(a);
  return fract(a.x / 2. + a.y * a.y * .75);
}
#define Bayer4(a) (Bayer2(.5*(a))*0.25 + Bayer2(a))
#define Bayer8(a) (Bayer4(.5*(a))*0.25 + Bayer2(a))

#define FBM_OCTAVES     5
#define FBM_LACUNARITY  1.25
#define FBM_GAIN        1.0

float hash11(float n){ return fract(sin(n)*43758.5453); }

float vnoise(vec3 p){
  vec3 ip = floor(p);
  vec3 fp = fract(p);
  float n000 = hash11(dot(ip + vec3(0.0,0.0,0.0), vec3(1.0,57.0,113.0)));
  float n100 = hash11(dot(ip + vec3(1.0,0.0,0.0), vec3(1.0,57.0,113.0)));
  float n010 = hash11(dot(ip + vec3(0.0,1.0,0.0), vec3(1.0,57.0,113.0)));
  float n110 = hash11(dot(ip + vec3(1.0,1.0,0.0), vec3(1.0,57.0,113.0)));
  float n001 = hash11(dot(ip + vec3(0.0,0.0,1.0), vec3(1.0,57.0,113.0)));
  float n101 = hash11(dot(ip + vec3(1.0,0.0,1.0), vec3(1.0,57.0,113.0)));
  float n011 = hash11(dot(ip + vec3(0.0,1.0,1.0), vec3(1.0,57.0,113.0)));
  float n111 = hash11(dot(ip + vec3(1.0,1.0,1.0), vec3(1.0,57.0,113.0)));
  vec3 w = fp*fp*fp*(fp*(fp*6.0-15.0)+10.0);
  float x00 = mix(n000, n100, w.x);
  float x10 = mix(n010, n110, w.x);
  float x01 = mix(n001, n101, w.x);
  float x11 = mix(n011, n111, w.x);
  float y0  = mix(x00, x10, w.y);
  float y1  = mix(x01, x11, w.y);
  return mix(y0, y1, w.z) * 2.0 - 1.0;
}

float fbm2(vec2 uv, float t){
  vec3 p = vec3(uv * uScale, t);
  float amp = 1.0;
  float freq = 1.0;
  float sum = 1.0;
  for (int i = 0; i < FBM_OCTAVES; ++i){
    sum  += amp * vnoise(p * freq);
    freq *= FBM_LACUNARITY;
    amp  *= FBM_GAIN;
  }
  return sum * 0.5 + 0.5;
}

float maskCircle(vec2 p, float cov){
  float r = sqrt(cov) * .25;
  float d = length(p - 0.5) - r;
  float aa = 0.5 * fwidth(d);
  return cov * (1.0 - smoothstep(-aa, aa, d * 2.0));
}

float maskTriangle(vec2 p, vec2 id, float cov){
  bool flip = mod(id.x + id.y, 2.0) > 0.5;
  if (flip) p.x = 1.0 - p.x;
  float r = sqrt(cov);
  float d  = p.y - r*(1.0 - p.x);
  float aa = fwidth(d);
  return cov * clamp(0.5 - d/aa, 0.0, 1.0);
}

float maskDiamond(vec2 p, float cov){
  float r = sqrt(cov) * 0.564;
  return step(abs(p.x - 0.49) + abs(p.y - 0.49), r);
}

void main(){
  float pixelSize = uPixelSize;
  vec2 fragCoord = gl_FragCoord.xy - uResolution * .5;
  float aspectRatio = uResolution.x / uResolution.y;

  vec2 pixelId = floor(fragCoord / pixelSize);
  vec2 pixelUV = fract(fragCoord / pixelSize);

  float cellPixelSize = 8.0 * pixelSize;
  vec2 cellId = floor(fragCoord / cellPixelSize);
  vec2 cellCoord = cellId * cellPixelSize;
  vec2 uv = cellCoord / uResolution * vec2(aspectRatio, 1.0);

  float base = fbm2(uv, uTime * 0.05);
  base = base * 0.5 - 0.65;

  float feed = base + (uDensity - 0.5) * 0.3;

  float speed     = uRippleSpeed;
  float thickness = uRippleThickness;
  const float dampT     = 1.0;
  const float dampR     = 10.0;

  if (uEnableRipples == 1) {
    for (int i = 0; i < MAX_CLICKS; ++i){
      vec2 pos = uClickPos[i];
      if (pos.x < 0.0) continue;
      float cellPixelSize = 8.0 * pixelSize;
      vec2 cuv = (((pos - uResolution * .5 - cellPixelSize * .5) / (uResolution))) * vec2(aspectRatio, 1.0);
      float t = max(uTime - uClickTimes[i], 0.0);
      float r = distance(uv, cuv);
      float waveR = speed * t;
      float ring  = exp(-pow((r - waveR) / thickness, 2.0));
      float atten = exp(-dampT * t) * exp(-dampR * r);
      feed = max(feed, ring * atten * uRippleIntensity);
    }
  }

  float bayer = Bayer8(fragCoord / uPixelSize) - 0.5;
  float bw = step(0.5, feed + bayer);

  float h = fract(sin(dot(floor(fragCoord / uPixelSize), vec2(127.1, 311.7))) * 43758.5453);
  float jitterScale = 1.0 + (h - 0.5) * uPixelJitter;
  float coverage = bw * jitterScale;
  float M;
  if      (uShapeType == SHAPE_CIRCLE)   M = maskCircle (pixelUV, coverage);
  else if (uShapeType == SHAPE_TRIANGLE) M = maskTriangle(pixelUV, pixelId, coverage);
  else if (uShapeType == SHAPE_DIAMOND)  M = maskDiamond(pixelUV, coverage);
  else                                   M = coverage;

  if (uEdgeFade > 0.0) {
    vec2 norm = gl_FragCoord.xy / uResolution;
    float edge = min(min(norm.x, norm.y), min(1.0 - norm.x, 1.0 - norm.y));
    float fade = smoothstep(0.0, uEdgeFade, edge);
    M *= fade;
  }

  vec3 color = uColor;
  vec3 srgbColor = mix(
    color * 12.92,
    1.055 * pow(color, vec3(1.0 / 2.4)) - 0.055,
    step(0.0031308, color)
  );

  fragColor = vec4(srgbColor, M);
}
`;

const createTouchTexture = () => {
    const size = 64;
    const canvas = document.createElement('canvas');
    canvas.width = size;
    canvas.height = size;
    const ctx = canvas.getContext('2d');
    if (!ctx) throw new Error('2D context not available');
    ctx.fillStyle = 'black';
    ctx.fillRect(0, 0, canvas.width, canvas.height);
    const texture = new THREE.Texture(canvas);
    texture.minFilter = THREE.LinearFilter;
    texture.magFilter = THREE.LinearFilter;
    texture.generateMipmaps = false;
    const trail = [];
    let last = null;
    const maxAge = 64;
    let radius = 0.1 * size;
    const speed = 1 / maxAge;
    const clear = () => {
        ctx.fillStyle = 'black';
        ctx.fillRect(0, 0, canvas.width, canvas.height);
    };
    const drawPoint = p => {
        const pos = { x: p.x * size, y: (1 - p.y) * size };
        let intensity = 1;
        const easeOutSine = t => Math.sin((t * Math.PI) / 2);
        const easeOutQuad = t => -t * (t - 2);
        if (p.age < maxAge * 0.3) intensity = easeOutSine(p.age / (maxAge * 0.3));
        else intensity = easeOutQuad(1 - (p.age - maxAge * 0.3) / (maxAge * 0.7)) || 0;
        intensity *= p.force;
        const color = `${((p.vx + 1) / 2) * 255}, ${((p.vy + 1) / 2) * 255}, ${intensity * 255}`;
        const offset = size * 5;
        ctx.shadowOffsetX = offset;
        ctx.shadowOffsetY = offset;
        ctx.shadowBlur = radius;
        ctx.shadowColor = `rgba(${color},${0.22 * intensity})`;
        ctx.beginPath();
        ctx.fillStyle = 'rgba(255,0,0,1)';
        ctx.arc(pos.x - offset, pos.y - offset, radius, 0, Math.PI * 2);
        ctx.fill();
    };
    const addTouch = norm => {
        let force = 0;
        let vx = 0;
        let vy = 0;
        if (last) {
            const dx = norm.x - last.x;
            const dy = norm.y - last.y;
            if (dx === 0 && dy === 0) return;
            const dd = dx * dx + dy * dy;
            const d = Math.sqrt(dd);
            vx = dx / (d || 1);
            vy = dy / (d || 1);
            force = Math.min(dd * 10000, 1);
        }
        last = { x: norm.x, y: norm.y };
        trail.push({ x: norm.x, y: norm.y, age: 0, force, vx, vy });
    };
    const update = () => {
        clear();
        for (let i = trail.length - 1; i >= 0; i--) {
            const point = trail[i];
            const f = point.force * speed * (1 - point.age / maxAge);
            point.x += point.vx * f;
            point.y += point.vy * f;
            point.age++;
            if (point.age > maxAge) trail.splice(i, 1);
        }
        for (let i = 0; i < trail.length; i++) drawPoint(trail[i]);
        texture.needsUpdate = true;
    };

    return {
        canvas,
        texture,
        addTouch,
        update,
        set radiusScale(v) {
            radius = 0.1 * size * v;
        },
        get radiusScale() {
            return radius / (0.1 * size);
        },
        size
    };
};

const createLiquidEffect = (texture, opts) => {
    // Simplified liquid effect - returns a mock object
    return {
        uniforms: new Map([
            ['uTexture', new THREE.Uniform(texture)],
            ['uStrength', new THREE.Uniform(opts?.strength ?? 0.025)],
            ['uTime', new THREE.Uniform(0)],
            ['uFreq', new THREE.Uniform(opts?.freq ?? 4.5)]
        ])
    };
};

const mapToPixels = (event, renderer) => {
    const rect = renderer.domElement.getBoundingClientRect();
    const scaleX = renderer.domElement.width / rect.width;
    const scaleY = renderer.domElement.height / rect.height;

    return {
        fx: (event.clientX - rect.left) * scaleX,
        fy: rect.height - (event.clientY - rect.top) * scaleY,
        w: renderer.domElement.width,
        h: renderer.domElement.height
    };
};

const initPixelBlastBackground = () => {
    const root = document.getElementById('pixelBlastRoot');
    if (!root) return null;

    const container = document.createElement('div');
    container.className = 'absolute inset-0';
    container.style.width = '100%';
    container.style.height = '100%';
    root.appendChild(container);

    const renderer = new THREE.WebGLRenderer({ alpha: true, antialias: true, powerPreference: 'high-performance' });
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    renderer.setClearAlpha(0);
    renderer.domElement.style.width = '100%';
    renderer.domElement.style.height = '100%';
    renderer.domElement.style.position = 'absolute';
    renderer.domElement.style.inset = '0';
    renderer.domElement.style.zIndex = '-1';
    container.appendChild(renderer.domElement);

    const scene = new THREE.Scene();
    const camera = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1);
    const uniforms = {
        uResolution: { value: new THREE.Vector2(0, 0) },
        uTime: { value: 0 },
        uColor: { value: new THREE.Color('#B497CF') },
        uClickPos: { value: Array.from({ length: MAX_CLICKS }, () => new THREE.Vector2(-1, -1)) },
        uClickTimes: { value: new Float32Array(MAX_CLICKS) },
        uShapeType: { value: SHAPE_MAP.square },
        uPixelSize: { value: 3 * renderer.getPixelRatio() },
        uScale: { value: 2 },
        uDensity: { value: 0.92 },
        uPixelJitter: { value: 0.1 },
        uEnableRipples: { value: 1 },
        uRippleSpeed: { value: 0.28 },
        uRippleThickness: { value: 0.12 },
        uRippleIntensity: { value: 1.0 },
        uEdgeFade: { value: 0.45 }
    };

    const material = new THREE.ShaderMaterial({
        vertexShader: VERTEX_SRC,
        fragmentShader: FRAGMENT_SRC,
        uniforms,
        transparent: true,
        depthTest: false,
        depthWrite: false,
        glslVersion: THREE.GLSL3
    });
    const quad = new THREE.Mesh(new THREE.PlaneGeometry(2, 2), material);
    scene.add(quad);

    const setSize = () => {
        const width = root.clientWidth || 1;
        const height = root.clientHeight || 1;
        renderer.setSize(width, height, false);
        uniforms.uResolution.value.set(renderer.domElement.width, renderer.domElement.height);
        uniforms.uPixelSize.value = 3 * renderer.getPixelRatio();
    };
    setSize();

    window.addEventListener('resize', setSize);

    let clickIndex = 0;
    renderer.domElement.addEventListener('pointerdown', (event) => {
        const { fx, fy } = mapToPixels(event, renderer);
        uniforms.uClickPos.value[clickIndex].set(fx, fy);
        uniforms.uClickTimes.value[clickIndex] = uniforms.uTime.value;
        clickIndex = (clickIndex + 1) % MAX_CLICKS;
    });

    const touch = createTouchTexture();
    touch.radiusScale = 1.2;
    
    renderer.domElement.addEventListener('pointermove', (event) => {
        const { fx, fy, w, h } = mapToPixels(event, renderer);
        touch.addTouch({ x: fx / w, y: fy / h });
    });

    const clock = new THREE.Clock();
    const timeOffset = Math.random() * 1000;
    let rafId = 0;

    const animate = () => {
        uniforms.uTime.value = timeOffset + clock.getElapsedTime() * 0.45;
        touch.update();
        renderer.render(scene, camera);
        rafId = requestAnimationFrame(animate);
    };

    rafId = requestAnimationFrame(animate);

    return {
        destroy() {
            window.removeEventListener('resize', setSize);
            cancelAnimationFrame(rafId);
            renderer.dispose();
            renderer.forceContextLoss();
            root.removeChild(container);
        }
    };
};

const updateTabUI = (mode) => {
    const tabPdf = document.getElementById('tabPdf');
    const tabYoutube = document.getElementById('tabYoutube');
    const pdfZone = document.getElementById('pdfZone');
    const youtubeZone = document.getElementById('youtubeZone');
    const pdfFile = document.getElementById('pdfFile');
    const youtubeUrl = document.getElementById('youtubeUrl');
    const fileNameDisplay = document.getElementById('fileNameDisplay');

    if (!tabPdf || !tabYoutube || !pdfZone || !youtubeZone) return;

    if (mode === 'pdf') {
        // Update tabs styling
        tabPdf.classList.add('active', 'bg-dark-700', 'text-white');
        tabPdf.classList.remove('text-gray-400');
        tabYoutube.classList.remove('active', 'bg-dark-700', 'text-white');
        tabYoutube.classList.add('text-gray-400');
        
        // Show/hide zones
        pdfZone.classList.remove('hidden');
        youtubeZone.classList.add('hidden');
        
        // Clear YouTube input
        if (youtubeUrl) youtubeUrl.value = '';
        
        // Focus on PDF zone
        if (pdfFile) pdfFile.focus();
    } else {
        // Update tabs styling
        tabYoutube.classList.add('active', 'bg-dark-700', 'text-white');
        tabYoutube.classList.remove('text-gray-400');
        tabPdf.classList.remove('active', 'bg-dark-700', 'text-white');
        tabPdf.classList.add('text-gray-400');
        
        // Show/hide zones
        youtubeZone.classList.remove('hidden');
        pdfZone.classList.add('hidden');
        
        // Clear PDF file input
        if (pdfFile) {
            pdfFile.value = '';
            if (fileNameDisplay) {
                fileNameDisplay.textContent = 'Supported format: .pdf';
                fileNameDisplay.classList.remove('text-brand-400');
            }
        }
        
        // Focus on YouTube URL input
        if (youtubeUrl) youtubeUrl.focus();
    }
};

const showLoadingOverlay = (show) => {
    const overlay = document.getElementById('loadingOverlay');
    if (!overlay) return;
    overlay.classList.toggle('hidden', !show);
    overlay.classList.toggle('flex', show);
};

const showResults = (data) => {
    const resultsSection = document.getElementById('resultsSection');
    const resultText = document.getElementById('resultText');
    const audioContainer = document.getElementById('audioContainer');
    const audioPlayer = document.getElementById('audioPlayer');
    const loadingOverlay = document.getElementById('loadingOverlay');

    if (!resultsSection || !resultText || !loadingOverlay) return;

    showLoadingOverlay(false);
    resultsSection.classList.remove('hidden');

    const htmlContent = data.result_text
        .replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>')
        .replace(/\n\n/g, '<br><br>')
        .replace(/\n- /g, '<br>• ');

    resultText.innerHTML = htmlContent;

    if (data.audio_url && audioContainer && audioPlayer) {
        audioContainer.classList.remove('hidden');
        audioPlayer.src = `http://127.0.0.1:8000${data.audio_url}`;
    } else if (audioContainer) {
        audioContainer.classList.add('hidden');
    }

    resultsSection.scrollIntoView({ behavior: 'smooth', block: 'start' });
};

const pollStatus = (taskId) => {
    const statusText = document.getElementById('statusText');
    if (statusText) statusText.textContent = 'Processing... this might take a moment.';
    console.log(`Starting to poll status for task: ${taskId}`);

    if (pollingInterval) clearInterval(pollingInterval);

    const interval = setInterval(async () => {
        try {
            const statusUrl = `${API_BASE}/status/${taskId}/`;
            console.log(`Polling: ${statusUrl}`);
            const response = await fetch(statusUrl);
            const data = await response.json();
            console.log(`Status response:`, data);
            
            if (!statusText) return;
            if (data.status) statusText.textContent = `Status: ${data.status.replace(/_/g, ' ')}`;
            
            if (data.status === 'COMPLETED') {
                clearInterval(interval);
                pollingInterval = null;
                console.log('Task completed successfully');
                showResults(data);
            } else if (data.status === 'FAILED') {
                clearInterval(interval);
                pollingInterval = null;
                console.error('Task failed:', data.error_message);
                alert(`Task failed: ${data.error_message}`);
                showLoadingOverlay(false);
            }
        } catch (error) {
            console.error('Polling error', error);
        }
    }, 2000);
    pollingInterval = interval;
};

window.copyResult = () => {
    const resultText = document.getElementById('resultText');
    if (!resultText) return;
    navigator.clipboard.writeText(resultText.innerText).then(() => {
        alert('Copied to clipboard!');
    });
};

const initializeUI = () => {
    const tabPdf = document.getElementById('tabPdf');
    const tabYoutube = document.getElementById('tabYoutube');
    const pdfFile = document.getElementById('pdfFile');
    const fileNameDisplay = document.getElementById('fileNameDisplay');
    const mainForm = document.getElementById('mainForm');
    const languageSelect = document.getElementById('languageSelect');
    const emailInput = document.getElementById('emailInput');
    const themeToggle = document.getElementById('themeToggle');

    // Initialize tabs with PDF as default
    updateTabUI('pdf');

    const setThemeIcon = (isDark) => {
        if (!themeToggle) return;
        themeToggle.innerHTML = isDark
            ? '<svg class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M21 12.79A9 9 0 1111.21 3a7 7 0 109.79 9.79z"></path></svg>'
            : '<svg class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 3v1m0 16v1m9-9h-1M4 12H3m16.364 6.364l-.707-.707M6.343 6.343l-.707-.707m12.728 0l-.707.707M6.343 17.657l-.707.707"></path></svg>';
    };

    const setTheme = (theme) => {
        const isDark = theme === 'dark';
        document.documentElement.classList.toggle('dark', isDark);
        document.body.classList.toggle('bg-dark-900', isDark);
        document.body.classList.toggle('text-gray-100', isDark);
        document.body.classList.toggle('bg-white', !isDark);
        document.body.classList.toggle('text-gray-900', !isDark);
        localStorage.setItem('summerEaseTheme', theme);
        setThemeIcon(isDark);
    };

    const storedTheme = localStorage.getItem('summerEaseTheme');
    const prefersDark = window.matchMedia('(prefers-color-scheme: dark)').matches;
    setTheme(storedTheme || (prefersDark ? 'dark' : 'light'));

    if (themeToggle) {
        themeToggle.addEventListener('click', () => {
            const nextTheme = document.documentElement.classList.contains('dark') ? 'light' : 'dark';
            setTheme(nextTheme);
        });
    }

    if (tabPdf && tabYoutube) {
        tabPdf.addEventListener('click', (event) => {
            event.preventDefault();
            updateTabUI('pdf');
        });
        tabYoutube.addEventListener('click', (event) => {
            event.preventDefault();
            updateTabUI('youtube');
        });
    }

    if (pdfFile && fileNameDisplay) {
        pdfFile.addEventListener('change', (event) => {
            if (event.target.files.length > 0) {
                fileNameDisplay.textContent = event.target.files[0].name;
                fileNameDisplay.classList.add('text-brand-400');
            } else {
                fileNameDisplay.textContent = 'Supported format: .pdf';
                fileNameDisplay.classList.remove('text-brand-400');
            }
        });
    }

    if (mainForm) {
        mainForm.addEventListener('submit', async (event) => {
            event.preventDefault();
            showLoadingOverlay(true);
            const currentMode = document.getElementById('youtubeZone').classList.contains('hidden') ? 'pdf' : 'youtube';
            const language = languageSelect?.value || 'en';
            const email = emailInput?.value || '';
            try {
                let endpoint = '';
                let payload = null;
                let isFormData = false;

                if (currentMode === 'pdf') {
                    const file = pdfFile?.files?.[0];
                    if (!file) {
                        alert('Please select a PDF file.');
                        showLoadingOverlay(false);
                        return;
                    }
                    endpoint = `${API_BASE}/upload-pdf/`;
                    payload = new FormData();
                    payload.append('file', file);
                    payload.append('language', language);
                    payload.append('email', email);
                    isFormData = true;
                } else {
                    const urlInput = document.getElementById('youtubeUrl')?.value || '';
                    if (!urlInput) {
                        alert('Please enter a YouTube URL.');
                        showLoadingOverlay(false);
                        return;
                    }
                    endpoint = `${API_BASE}/process-youtube/`;
                    payload = JSON.stringify({ url: urlInput, language, email });
                }

                console.log(`Sending request to: ${endpoint}`);
                const headers = isFormData ? {} : { 'Content-Type': 'application/json' };
                const response = await fetch(endpoint, { 
                    method: 'POST', 
                    headers, 
                    body: payload,
                    credentials: 'include'
                });
                
                const data = await response.json();
                console.log('Response status:', response.status);
                console.log('Response data:', data);
                
                if (!response.ok) {
                    throw new Error(data.error || `Server error: ${response.status}`);
                }
                
                if (!data.task_id) {
                    throw new Error('No task ID returned from server');
                }
                
                console.log(`Task created: ${data.task_id}`);
                pollStatus(data.task_id);
            } catch (error) {
                console.error('Form submission error:', error);
                alert(`Error: ${error.message}`);
                showLoadingOverlay(false);
            }
        });
    }
};

// ============ Dithered Waves Effect (No External Dependencies) ============
const initDitheredWaves = () => {
    const root = document.getElementById('ditheredWavesRoot');
    if (!root) return null;

    const canvas = document.createElement('canvas');
    canvas.style.width = '100%';
    canvas.style.height = '100%';
    canvas.style.position = 'absolute';
    canvas.style.inset = '0';
    canvas.style.zIndex = '0';
    canvas.style.opacity = '0.6';
    root.appendChild(canvas);

    const ctx = canvas.getContext('2d');
    if (!ctx) return null;

    const dpr = window.devicePixelRatio || 1;
    const setCanvasSize = () => {
        const rect = root.getBoundingClientRect();
        canvas.width = rect.width * dpr;
        canvas.height = rect.height * dpr;
        ctx.scale(dpr, dpr);
    };
    setCanvasSize();
    window.addEventListener('resize', setCanvasSize);

    let time = 0;
    const waveParams = {
        speed: 0.5,
        frequency: 0.008,
        amplitude: 40,
        colorNum: 4,
        pixelSize: 3
    };

    const bayerMatrix = [
        [0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]
    ];

    const hash = (x, y) => {
        const n = Math.sin(x * 12.9898 + y * 78.233) * 43758.5453;
        return n - Math.floor(n);
    };

    const smoothstep = (edge0, edge1, x) => {
        const t = Math.max(0, Math.min(1, (x - edge0) / (edge1 - edge0)));
        return t * t * (3.0 - 2.0 * t);
    };

    const animate = () => {
        time += 0.016;
        const w = canvas.width / dpr;
        const h = canvas.height / dpr;

        const imageData = ctx.createImageData(w, h);
        const data = imageData.data;

        for (let py = 0; py < h; py += waveParams.pixelSize) {
            for (let px = 0; px < w; px += waveParams.pixelSize) {
                let value = 0;
                const x = px / 100;
                const y = py / 100;

                // Perlin-like noise with sine waves
                for (let i = 0; i < 3; i++) {
                    const freq = waveParams.frequency * Math.pow(2, i);
                    const amp = Math.pow(0.5, i);
                    value += Math.sin((x + time * waveParams.speed) * freq) * amp;
                    value += Math.sin((y + time * waveParams.speed * 0.7) * freq) * amp;
                }
                
                value = (value + 1.5) / 3; // Normalize to 0-1
                value = Math.max(0, Math.min(1, value));

                // Dithering with Bayer matrix
                const bayerX = Math.floor(px / waveParams.pixelSize) % 4;
                const bayerY = Math.floor(py / waveParams.pixelSize) % 4;
                const bayerThreshold = bayerMatrix[bayerY][bayerX] / 16;

                value += (bayerThreshold - 0.5) * 0.1;

                // Quantize to colorNum levels
                const quantized = Math.round(value * (waveParams.colorNum - 1)) / (waveParams.colorNum - 1);
                const colorValue = Math.floor(quantized * 255);

                // Fill the pixel block with the color
                for (let oy = 0; oy < waveParams.pixelSize && py + oy < h; oy++) {
                    for (let ox = 0; ox < waveParams.pixelSize && px + ox < w; ox++) {
                        const idx = ((py + oy) * w + (px + ox)) * 4;
                        data[idx] = colorValue;      // R
                        data[idx + 1] = colorValue;  // G
                        data[idx + 2] = colorValue;  // B
                        data[idx + 3] = 200;         // A
                    }
                }
            }
        }

        ctx.putImageData(imageData, 0, 0);
        requestAnimationFrame(animate);
    };

    animate();

    return {
        destroy() {
            window.removeEventListener('resize', setCanvasSize);
            root.removeChild(canvas);
        }
    };
};

initializeUI();
initPixelBlastBackground();
initDitheredWaves();
