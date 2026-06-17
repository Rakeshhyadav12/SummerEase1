# SummerEase - AI Multilingual Content Summarizer

A production-ready Django web application that processes PDFs and YouTube links, generates intelligent summaries, translates them into multiple languages (Kannada, Hindi, Telugu), provides text-to-speech (TTS) audio files, and optionally fires an n8n webhook email delivery.

## Features

- **Document Processing**: Use `fitz` (PyMuPDF) to handle and chunk large PDF files securely.
- **YouTube Transcript**: Fetch and clean English transcripts instantly from standard YouTube links.
- **AI Summarization**: Integrates with OpenAI APIs to process large text and extract insights and bullet points.
- **Localization**: Uses Deep Translator to translate LLM outputs smoothly without character limits holding us back.
- **Audio Output**: Uses Google TTS (`gTTS`) to immediately construct and save `.mp3` podcasts of your summaries.
- **Webhook Integration**: Send HTTP POST requests to your n8n workflow for email automation.
- **Asynchronous Execution**: Thread-based background workers keep the REST API non-blocking.
- **Stunning Frontend**: Ships with a glassmorphism dynamic UI using Vanilla JS + Tailwind.

## Setup Instructions

### Environment Setup

1. Copy `.env.example` to `.env`.
2. Fill your `.env` with an OpenAI Key and an n8n webhook URL.

```env
OPENAI_API_KEY=sk-xxxx
N8N_WEBHOOK_URL=https://your-n8n.com/webhook/...
```

### Installation

1. Activate your virtual environment: `.\venv\Scripts\activate` (Windows)
2. Install dependencies: `pip install -r requirements.txt`
3. Run migrations: `python manage.py migrate`

### Running the App

1. **Backend**: 
   ```bash
   python manage.py runserver
   ```
2. **Frontend**: 
   Since it's a completely decoupled frontend, you can serve it via Live Server, or simple python server:
   ```bash
   cd frontend
   python -m http.server 3000
   ```
   Navigate to `http://localhost:3000` to interact.

## Architecture & Code

- Backend is entirely modular inside `api/services/`.
- Frontend implements a background polling architecture to fetch threaded results via DRF.



Steps to Use SummerEase

1. Open the Website
Launch the SummerEase web application in your browser.
The home page displays options for PDF summarization and YouTube summarization.

2. Choose the Content Source

You can either:
Upload a PDF document, or
Paste a YouTube video link.

3. Select Preferred Language

Choose the language in which you want the summary:

English
Kannada
Hindi
Telugu


4. Enter Your Email Address

Provide your email ID to receive the generated summary and audio file automatically.

5. Click "Create Summary"
The system starts processing the uploaded document or YouTube video.
Processing status messages are shown on the screen.

6. Wait for Processing

The system performs:

Content extraction
AI summarization
Translation
Audio generation

Status updates such as:

Summarizing
Translating
Generating Audio
Sending Email
are displayed.

7. View the Generated Summary
The summarized content appears on the screen.
The summary is displayed in the language selected by the user.

8. Listen to the Audio Summary
An audio player is provided.
Users can play the generated MP3 summary directly from the website.

9. Copy the Summary (Optional)
Click the Copy Text button to copy the generated summary for future use.

10. Check Your Email
The system automatically sends the summary and audio file to the registered email address.
Users can access the content later without revisiting the website.
