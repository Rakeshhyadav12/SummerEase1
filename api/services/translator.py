from deep_translator import GoogleTranslator

def translate_text(text: str, target_language: str) -> str:
    """
    Translates text to the target language code.
    Supported target_languages: 'kn' (Kannada), 'hi' (Hindi), 'te' (Telugu)
    """
    valid_langs = ['kn', 'hi', 'te']
    if target_language not in valid_langs:
        raise ValueError(f"Language {target_language} is not supported. Use one of {valid_langs}")
        
    try:
        # Check text length limit (Google Translate API has 5k chunk limits)
        # Deep translator handles some chunking but it's safe to do manually if it's very large.
        translator = GoogleTranslator(source='auto', target=target_language)
        
        # We split by double newlines to preserve formatting as much as possible, 
        # but deep-translator handles limits up to 5000 chars.
        
        if len(text) < 4500:
            return translator.translate(text)
        else:
            # Simple chunking by character if too large
            chunks = [text[i:i+4500] for i in range(0, len(text), 4500)]
            translated_chunks = []
            for chunk in chunks:
                translated_chunks.append(translator.translate(chunk))
            return "".join(translated_chunks)
            
    except Exception as e:
        raise Exception(f"Translation failed: {str(e)}")
