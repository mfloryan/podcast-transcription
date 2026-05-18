import logging
import mlx_whisper

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")

audio_file = "podcast.wav"
# Populate with your specific names and Spanish terms
prompt = "To jest podkast Podsumowanie Tygodnia."

# Clean, isolated local path via the symlink
model_path = "./whisper-model"


# Uses the large-v3 model for maximum multilingual accuracy
result = mlx_whisper.transcribe(
    audio_file,
    path_or_hf_repo=model_path,
    initial_prompt=prompt,
    language="pl", # Forces the primary language decoding
    verbose=True,

    # Core loop breaking parameters
    condition_on_previous_text=False,  # Eliminates the history bias causing the minute 55 loop
    compression_ratio_threshold=2.4,   # Rejects the minute 39 single-token flood
    no_speech_threshold=0.6,           # Prevents trailing silences from seeding loops

    # Temperature fallbacks
    temperature=(0.0, 0.2, 0.4, 0.6),  # Tells the model how to step up randomness if a loop is caught
    best_of=5
)

# --- ANSI Escape Color Definitions ---
GREEN = "\033[38;5;40m"     # High confidence
YELLOW = "\033[38;5;214m"   # Medium uncertainty
RED = "\033[38;5;196m"      # High risk / Low confidence
RESET = "\033[0m"

print("\n--- Visualizing Transcript Confidence Profiles ---")

for segment in result["segments"]:
    start = segment["start"]
    end = segment["end"]
    text = segment["text"].strip()
    avg_logprob = segment.get("avg_logprob", 0.0)

    # 1. Map logprob to distinct color thresholds
    if avg_logprob >= -0.4:
        color = GREEN
    elif -0.4 > avg_logprob >= -1.0:
        color = YELLOW
    else:
        color = RED  # Model is guessing or looping here

    # 2. Format timestamps
    start_str = f"{int(start//3600):02d}:{int((start%3600)//60):02d}:{int(start%60):02d}"
    end_str = f"{int(end//3600):02d}:{int((end%3600)//60):02d}:{int(end%60):02d}"

    # 3. Print colored line with metric tracking metadata
    print(f"[{start_str} --> {end_str}] ({color}logprob: {avg_logprob:+.2f}{RESET}) {color}{text}{RESET}")

# Export as a structured, diff-friendly text file
output_file = "transcript_timestamps.txt"
with open(output_file, "w", encoding="utf-8") as f:
    for segment in result["segments"]:
        start = segment["start"]
        end = segment["end"]
        text = segment["text"].strip()

        # Formats to standard [HH:MM:SS] structure
        start_str = f"{int(start//3600):02d}:{int((start%3600)//60):02d}:{int(start%60):02d}"
        end_str = f"{int(end//3600):02d}:{int((end%3600)//60):02d}:{int(end%60):02d}"

        # Prints to console in real-time if desired, and writes to file
        line = f"[{start_str} --> {end_str}]  {text}\n"
        print(line, end="")
        f.write(line)