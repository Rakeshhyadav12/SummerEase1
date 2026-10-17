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
let pollingInterval = null;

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
    const metricsContainer = document.getElementById('metricsContainer');
    const bertScoreValue = document.getElementById('bertScoreValue');
    const rougeScoreValue = document.getElementById('rougeScoreValue');
    const winnerScoreDisplay = document.getElementById('winnerScoreDisplay');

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

    if (data.evaluation_metrics && metricsContainer) {
        metricsContainer.classList.remove('hidden');
        metricsContainer.classList.add('flex');
        const metrics = data.evaluation_metrics;
        
        let bertF1 = 0;
        let rougeLF1 = 0;
        
        if (metrics.bertscore) {
            bertF1 = (metrics.bertscore.f1 * 100).toFixed(1);
            bertScoreValue.textContent = `${bertF1}%`;
        }
        
        if (metrics.rouge && metrics.rouge.rougeL) {
            rougeLF1 = (metrics.rouge.rougeL.fmeasure * 100).toFixed(1);
            rougeScoreValue.textContent = `${rougeLF1}%`;
        }
        
        const highestScore = Math.max(parseFloat(bertF1) || 0, parseFloat(rougeLF1) || 0);
        if (winnerScoreDisplay) {
            winnerScoreDisplay.textContent = `${highestScore.toFixed(1)}%`;
        }
    } else if (metricsContainer) {
        metricsContainer.classList.add('hidden');
        metricsContainer.classList.remove('flex');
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

    // Tabs are removed, no need to add listeners for them.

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
            const language = languageSelect?.value || 'en';
            const email = emailInput?.value || '';
            try {
                const file = pdfFile?.files?.[0];
                const urlInput = document.getElementById('youtubeUrl')?.value || '';
                
                if (!file && !urlInput) {
                    alert('Please provide either a PDF file, a YouTube URL, or both.');
                    showLoadingOverlay(false);
                    return;
                }

                const endpoint = `${API_BASE}/process-unified/`;
                const payload = new FormData();
                
                if (file) payload.append('pdf_file', file);
                if (urlInput) payload.append('youtube_url', urlInput);
                
                payload.append('language', language);
                payload.append('email', email);

                console.log(`Sending unified request to: ${endpoint}`);
                const response = await fetch(endpoint, { 
                    method: 'POST', 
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

initializeUI();
