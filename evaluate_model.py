import argparse
import sys
import json
import os

# Ensure the django project can be imported if this script is run from anywhere
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'SummerEase.settings')
import django
django.setup()

from api.services.evaluation import evaluate_summary

def main():
    parser = argparse.ArgumentParser(description="Evaluate generated summaries against reference summaries using ROUGE and BERTScore.")
    parser.add_argument("--generated", type=str, required=True, help="Path to the file containing the generated summary.")
    parser.add_argument("--reference", type=str, required=True, help="Path to the file containing the reference summary.")
    parser.add_argument("--output", type=str, default=None, help="Optional path to save the JSON results.")
    
    args = parser.parse_args()
    
    try:
        with open(args.generated, 'r', encoding='utf-8') as f:
            gen_text = f.read()
    except FileNotFoundError:
        print(f"Error: Generated file not found: {args.generated}")
        sys.exit(1)
        
    try:
        with open(args.reference, 'r', encoding='utf-8') as f:
            ref_text = f.read()
    except FileNotFoundError:
        print(f"Error: Reference file not found: {args.reference}")
        sys.exit(1)
        
    print(f"Evaluating {args.generated} against {args.reference}...")
    
    results = evaluate_summary(gen_text, ref_text)
    
    # Print results nicely
    print("\n--- ROUGE Scores ---")
    if results.get('rouge'):
        for rouge_type, scores in results['rouge'].items():
            print(f"{rouge_type.upper()}: Precision={scores['precision']:.4f}, Recall={scores['recall']:.4f}, F1={scores['fmeasure']:.4f}")
    else:
        print("ROUGE scores could not be calculated.")
        
    print("\n--- BERTScore ---")
    if results.get('bertscore'):
        bs = results['bertscore']
        print(f"Precision={bs['precision']:.4f}, Recall={bs['recall']:.4f}, F1={bs['f1']:.4f}")
    else:
        print("BERTScore could not be calculated.")
        
    if args.output:
        with open(args.output, 'w', encoding='utf-8') as f:
            json.dump(results, f, indent=4)
        print(f"\nResults saved to {args.output}")

if __name__ == "__main__":
    main()
