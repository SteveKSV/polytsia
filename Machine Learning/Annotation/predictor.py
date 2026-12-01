from transformers import pipeline

class EmotionPredictor:
    def __init__(self):
        self.model_version = "roadtoheal-emotion-v1"
        
        model_name = "tabularisai/multilingual-emotion-classification"
        print(f"Loading Lightweight Hugging Face model ({model_name})...")
        
        # Додаємо truncation=True, щоб моделі автоматично "обрізали" довгі тексти до 512 токенів
        self.classifier = pipeline(
            "text-classification",
            model=model_name,
            top_k=None,
            truncation=True,
            max_length=512
        )

    def predict(self, text: str) -> dict:
        predictions = self.classifier(text)[0]
        probabilities = {item['label']: float(item['score']) for item in predictions}
        
        top_prediction = max(predictions, key=lambda x: x['score'])
        top_emotion = top_prediction['label']
        confidence = float(top_prediction['score'])

        return {
            "emotion": top_emotion,
            "confidence": confidence,
            "probabilities": probabilities,
            "model_version": self.model_version
        }