from Scripts.models import get_embedding
import numpy as np
import json

with open("4-16_line_poems_with_topics.json", mode="r", encoding="UTF-8") as poem_file:
    dataset_poems = json.load(poem_file)


just_lines = ["\n".join(poem["lines"]) for poem in dataset_poems]

embeddings = get_embedding(poems=just_lines)

np.save("4-16_line_poem_embeddings.npy", embeddings)


