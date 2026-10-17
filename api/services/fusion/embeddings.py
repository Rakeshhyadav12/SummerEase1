from sentence_transformers import SentenceTransformer

class EmbeddingsModel:
    """
    Singleton wrapper for the sentence-transformers model.
    Loads the 'all-MiniLM-L6-v2' model once on demand.
    """
    _model = None

    @classmethod
    def get_model(cls) -> SentenceTransformer:
        """
        Retrieves the singleton instance of the SentenceTransformer model.

        Inputs:
            None
        Outputs:
            SentenceTransformer: The loaded sentence-transformer model instance.
        """
        if cls._model is None:
            cls._model = SentenceTransformer('all-MiniLM-L6-v2')
        return cls._model
