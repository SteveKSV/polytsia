import json
import os
from predictor import EmotionPredictor

INPUT_FILE = "../Preprocessing/clean_fragments.jsonl"
OUTPUT_FILE = "../Experiments/data/analyzed_fragments.jsonl"

def main():
    if not os.path.exists(INPUT_FILE):
        print(f"Error: Input file {INPUT_FILE} not found!")
        return

    print("Initializing predictor for batch dataset analysis...")
    predictor = EmotionPredictor()

    print(f"Reading from {INPUT_FILE} and writing to {OUTPUT_FILE}...")
    
    processed_count = 0
    with open(INPUT_FILE, "r", encoding="utf-8") as input_file, \
         open(OUTPUT_FILE, "w", encoding="utf-8") as output_file:
        
        for line in input_file:
            if not line.strip():
                continue
            
            fragment = json.loads(line)
            text = fragment.get("text", "")
            
            # Отримуємо прогноз емоції через модель напряму
            prediction = predictor.predict(text)
            
            # Додаємо блок емоцій до фрагмента
            fragment["emotion"] = prediction
            
            # Записуємо рядок у новий файл
            output_file.write(json.dumps(fragment, ensure_ascii=False) + "\n")
            processed_count += 1
            
            if processed_count % 100 == 0:
                print(f"Processed {processed_count} fragments...")

    print(f"Done! Successfully analyzed {processed_count} fragments. Result saved to {OUTPUT_FILE}")

if __name__ == "__main__":
    main()