import threading
import logging
from rest_framework.decorators import api_view, parser_classes
from rest_framework.parsers import MultiPartParser, JSONParser
from rest_framework.response import Response
from django.core.files.storage import default_storage
from django.core.files.base import ContentFile
import os

from .models import ProcessTask
from .services import (
    extract_text_from_pdf, extract_transcript_from_youtube,
    summarize_text, translate_text, generate_audio, send_n8n_webhook
)
from .services.fusion.pipeline import run_cmkf
from .services.evaluation import evaluate_summary

logger = logging.getLogger(__name__)

def run_processing_pipeline(task_id, text, target_language, email, base_url=""):
    task = ProcessTask.objects.get(id=task_id)
    try:
        if not text or len(text.strip()) == 0:
            raise ValueError("No text extracted to process")
            
        task.status = 'SUMMARIZING'
        task.save()
        logger.info(f"Task {task_id}: Summarizing text...")
        summary = summarize_text(text)
        
        task.status = 'TRANSLATING'
        task.save()
        logger.info(f"Task {task_id}: Translating to {target_language}...")
        if target_language != 'en':
            translated_summary = translate_text(summary, target_language)
        else:
            translated_summary = summary
            
        task.status = 'GENERATING_AUDIO'
        task.save()
        logger.info(f"Task {task_id}: Generating audio...")
        audio_url = generate_audio(translated_summary, target_language if target_language != 'en' else 'en')
        
        if email:
            task.status = 'SENDING_EMAIL'
            task.save()
            logger.info(f"Task {task_id}: Sending email...")
            try:
                send_n8n_webhook(translated_summary, audio_url, email, base_url)
            except Exception as e:
                logger.warning(f"Task {task_id}: Email send failed: {str(e)}")
        
        task.status = 'COMPLETED'
        task.result_text = translated_summary
        task.audio_url = audio_url
        task.save()
        logger.info(f"Task {task_id}: Completed successfully")
    except Exception as e:
        logger.error(f"Task {task_id}: Pipeline failed - {str(e)}")
        task.status = 'FAILED'
        task.error_message = str(e)
        task.save()


@api_view(['POST'])
@parser_classes([MultiPartParser])
def upload_pdf(request):
    pdf_file = request.FILES.get('file')
    target_language = request.data.get('language', 'en')
    email = request.data.get('email', '')
    
    if not pdf_file:
        logger.warning("PDF upload attempted without file")
        return Response({'error': 'No file provided'}, status=400)
    
    # Validate language
    valid_langs = ['en', 'kn', 'hi', 'te']
    if target_language not in valid_langs:
        logger.warning(f"Invalid language requested: {target_language}")
        return Response({'error': f'Invalid language. Supported: {valid_langs}'}, status=400)
    
    # Create task first
    task = ProcessTask.objects.create(status='EXTRACTING', error_message='')
    logger.info(f"Created task {task.id} for PDF upload: {pdf_file.name}")
    
    # Save the file temporarily
    path = default_storage.save(f'tmp/{pdf_file.name}', ContentFile(pdf_file.read()))
    full_path = os.path.join(default_storage.location, path)
    
    try:
        # Extract text synchronously
        logger.info(f"Task {task.id}: Extracting text from PDF...")
        text = extract_text_from_pdf(full_path)
        
        if not text or len(text.strip()) == 0:
            raise ValueError("PDF appears to be empty or could not be read")
            
        logger.info(f"Task {task.id}: Extracted {len(text)} characters")
        
    except Exception as e:
        logger.error(f"Task {task.id}: PDF extraction failed - {str(e)}")
        task.status = 'FAILED'
        task.error_message = str(e)
        task.save()
        return Response({'error': str(e), 'task_id': task.id}, status=500)
    finally:
        # Clean up tmp file
        try:
            if os.path.exists(full_path):
                os.remove(full_path)
        except Exception as e:
            logger.warning(f"Could not clean up temp file: {str(e)}")
            
    # Start processing thread
    base_url = request.build_absolute_uri('/')
    thread = threading.Thread(target=run_processing_pipeline, args=(task.id, text, target_language, email, base_url))
    thread.daemon = False
    thread.start()
    
    return Response({'task_id': task.id, 'status': 'PROCESSING'})


@api_view(['POST'])
@parser_classes([JSONParser])
def process_youtube(request):
    url = request.data.get('url')
    target_language = request.data.get('language', 'en')
    email = request.data.get('email', '')
    
    if not url or not isinstance(url, str) or len(url.strip()) == 0:
        logger.warning("YouTube processing attempted without valid URL")
        return Response({'error': 'No valid YouTube URL provided'}, status=400)
    
    # Validate language
    valid_langs = ['en', 'kn', 'hi', 'te']
    if target_language not in valid_langs:
        logger.warning(f"Invalid language requested: {target_language}")
        return Response({'error': f'Invalid language. Supported: {valid_langs}'}, status=400)
        
    task = ProcessTask.objects.create(status='EXTRACTING', error_message='')
    logger.info(f"Created task {task.id} for YouTube URL: {url[:50]}...")
    
    try:
        logger.info(f"Task {task.id}: Extracting YouTube transcript...")
        text = extract_transcript_from_youtube(url)
        
        if not text or len(text.strip()) == 0:
            raise ValueError("Could not extract transcript from YouTube video")
            
        logger.info(f"Task {task.id}: Extracted {len(text)} characters")
        
    except Exception as e:
        logger.error(f"Task {task.id}: YouTube extraction failed - {str(e)}")
        task.status = 'FAILED'
        task.error_message = str(e)
        task.save()
        return Response({'error': str(e), 'task_id': task.id}, status=500)
    
    # Start processing thread
    base_url = request.build_absolute_uri('/')
    thread = threading.Thread(target=run_processing_pipeline, args=(task.id, text, target_language, email, base_url))
    thread.daemon = False
    thread.start()
    
    return Response({'task_id': task.id, 'status': 'PROCESSING'})

@api_view(['GET'])
def get_task_status(request, task_id):
    try:
        task = ProcessTask.objects.get(id=task_id)
        response_data = {
            'id': task.id,
            'status': task.status,
            'result_text': task.result_text or '',
            'audio_url': task.audio_url or '',
            'error_message': task.error_message or '',
            'evaluation_metrics': task.evaluation_metrics
        }
        return Response(response_data)
    except ProcessTask.DoesNotExist:
        logger.warning(f"Status check for non-existent task: {task_id}")
        return Response({'error': 'Task not found'}, status=404)
    except Exception as e:
        logger.error(f"Error retrieving task status: {str(e)}")
        return Response({'error': 'Internal server error'}, status=500)


def run_fusion_pipeline(task_id, text_pdf, text_yt, target_language, email, base_url=""):
    """
    Background worker thread orchestrating the CMKF pipeline and post-processing stages.

    Inputs:
        task_id (str): The ID of the ProcessTask model.
        text_pdf (str): The extracted PDF text.
        text_yt (str): The extracted YouTube transcript text.
        target_language (str): Target translation language.
        email (str): The recipient email.
        base_url (str): The base domain URL for media links.
    Outputs:
        None (updates database task status in-place).
    """
    task = ProcessTask.objects.get(id=task_id)
    try:
        if (not text_pdf or len(text_pdf.strip()) == 0) and (not text_yt or len(text_yt.strip()) == 0):
            raise ValueError("No text extracted from either PDF or YouTube to process")
            
        task.status = 'SUMMARIZING'
        task.save()
        logger.info(f"Task {task_id}: Running CMKF summarization pipeline...")
        summary = run_cmkf(text_pdf, text_yt)
        
        task.status = 'TRANSLATING'
        task.save()
        logger.info(f"Task {task_id}: Translating to {target_language}...")
        if target_language != 'en':
            translated_summary = translate_text(summary, target_language)
        else:
            translated_summary = summary
            
        task.status = 'GENERATING_AUDIO'
        task.save()
        logger.info(f"Task {task_id}: Generating audio...")
        audio_url = generate_audio(translated_summary, target_language if target_language != 'en' else 'en')
        
        if email:
            task.status = 'SENDING_EMAIL'
            task.save()
            logger.info(f"Task {task_id}: Sending email...")
            try:
                send_n8n_webhook(translated_summary, audio_url, email, base_url)
            except Exception as e:
                logger.warning(f"Task {task_id}: Email send failed: {str(e)}")
        
        task.status = 'COMPLETED'
        task.result_text = translated_summary
        task.audio_url = audio_url
        
        source_text = f"{text_pdf}\n{text_yt}".strip()
        if source_text:
            try:
                # Truncate source_text to prevent BERTScore (roberta-large) from hanging the CPU for 10 minutes on massive PDFs
                words = source_text.split()
                if len(words) > 500:
                    source_text = " ".join(words[:500])
                    
                logger.info(f"Task {task_id}: Calculating evaluation metrics against source text...")
                metrics = evaluate_summary(summary, source_text)
                task.evaluation_metrics = metrics
            except Exception as eval_e:
                logger.warning(f"Task {task_id}: Evaluation failed: {eval_e}")
                
        task.save()
        logger.info(f"Task {task_id}: Completed successfully")
    except Exception as e:
        logger.error(f"Task {task_id}: Fusion pipeline failed - {str(e)}")
        task.status = 'FAILED'
        task.error_message = str(e)
        task.save()


@api_view(['POST'])
@parser_classes([MultiPartParser])
def process_unified(request):
    """
    Django REST endpoint processing an optional PDF file and YouTube transcript together.

    Inputs:
        request (HttpRequest): Django rest framework request object containing files and post data.
    Outputs:
        Response: HTTP JSON response containing the created task_id and status.
    """
    pdf_file = request.FILES.get('pdf_file') or request.FILES.get('file')
    yt_url = request.data.get('youtube_url', '')
    target_language = request.data.get('language', 'en')
    email = request.data.get('email', '')
    
    # Validate language
    valid_langs = ['en', 'kn', 'hi', 'te']
    if target_language not in valid_langs:
        logger.warning(f"Invalid language requested: {target_language}")
        return Response({'error': f'Invalid language. Supported: {valid_langs}'}, status=400)
        
    if not pdf_file and (not yt_url or not isinstance(yt_url, str) or len(yt_url.strip()) == 0):
        logger.warning("Unified processing attempted without file or YouTube URL")
        return Response({'error': 'Require at least one source: PDF file or YouTube URL.'}, status=400)
        
    # Create task first
    task = ProcessTask.objects.create(status='EXTRACTING', error_message='')
    logger.info(f"Created task {task.id} for unified processing")
    
    text_pdf = ""
    text_yt = ""
    full_path = None
    
    try:
        # Extract PDF text if present
        if pdf_file:
            logger.info(f"Task {task.id}: Saving and extracting text from PDF: {pdf_file.name}")
            path = default_storage.save(f'tmp/{pdf_file.name}', ContentFile(pdf_file.read()))
            full_path = os.path.join(default_storage.location, path)
            text_pdf = extract_text_from_pdf(full_path)
            if not text_pdf or len(text_pdf.strip()) == 0:
                raise ValueError("PDF appears to be empty or could not be read")
            logger.info(f"Task {task.id}: Extracted {len(text_pdf)} characters from PDF")
            
        # Extract YouTube transcript if present
        if yt_url and isinstance(yt_url, str) and len(yt_url.strip()) > 0:
            logger.info(f"Task {task.id}: Extracting YouTube transcript for URL: {yt_url[:50]}...")
            text_yt = extract_transcript_from_youtube(yt_url)
            if not text_yt or len(text_yt.strip()) == 0:
                raise ValueError("Could not extract transcript from YouTube video")
            logger.info(f"Task {task.id}: Extracted {len(text_yt)} characters from YouTube transcript")
            
    except Exception as e:
        logger.error(f"Task {task.id}: Extraction failed - {str(e)}")
        task.status = 'FAILED'
        task.error_message = str(e)
        task.save()
        return Response({'error': str(e), 'task_id': task.id}, status=500)
    finally:
        # Clean up tmp file
        if full_path:
            try:
                if os.path.exists(full_path):
                    os.remove(full_path)
            except Exception as e:
                logger.warning(f"Could not clean up temp file: {str(e)}")
                
    # Start processing thread
    base_url = request.build_absolute_uri('/')
    thread = threading.Thread(target=run_fusion_pipeline, args=(task.id, text_pdf, text_yt, target_language, email, base_url))
    thread.daemon = False
    thread.start()
    
    return Response({'task_id': task.id, 'status': 'PROCESSING'})

@api_view(['POST'])
@parser_classes([JSONParser])
def evaluate_metrics(request):
    """
    Evaluates the generated summary against a reference summary.
    Expects JSON: {"generated_summary": "...", "reference_summary": "..."}
    """
    generated = request.data.get('generated_summary')
    reference = request.data.get('reference_summary')
    
    if not generated or not reference:
        return Response(
            {'error': 'Both generated_summary and reference_summary are required.'},
            status=400
        )
        
    try:
        results = evaluate_summary(generated, reference)
        return Response(results, status=200)
    except Exception as e:
        logger.error(f"Error during evaluation: {e}")
        return Response({'error': str(e)}, status=500)
