import os
import numpy as np
os.environ["HF_HUB_OFFLINE"] = "1"

# modules needed for the huggingface models
import torch
from transformers import AutoModelForCausalLM, AutoTokenizer
from sentence_transformers import SentenceTransformer

# Generative model setup copied from https://huggingface.co/Qwen/Qwen2.5-3B-Instruct

gen_model_name = "Qwen/Qwen2.5-3B-Instruct"

gen_model = AutoModelForCausalLM.from_pretrained(
    gen_model_name,
    dtype=torch.float16, # Decided to set manually for more transparancy.
#    dtype=torch.int8, # Does not work with Qwen2.5
).to("cuda") # Likewise decided to explicitly move process to GPU. 
             # It will fail if no GPU is available.

tokenizer = AutoTokenizer.from_pretrained(gen_model_name)

# Embedding model setup from https://huggingface.co/Qwen/Qwen3-Embedding-0.6B

embedding_model = SentenceTransformer("Qwen/Qwen3-Embedding-0.6B")

def batch_send_to_model(**kwargs):

    for k, v in kwargs.items():
        match k:
            case "contexts":
                contexts = v
            case "prompts":
                prompts = v
            case "agents":
                agents = v
            case "prompt_tag":
                prompt_tag = v
            case _:
                print("batch_send_to_model does not regognise the kwarg ", k)

    text = []

    inputs = zip(contexts, prompts)

    for context, prompt in inputs:
    
        messages = [
            {"role": "system", "content": context},
            {"role": "user", "content": prompt}
        ]
    
        text.append(tokenizer.apply_chat_template(
            messages,
            tokenize=False,
            add_generation_prompt=True
        ))

    model_inputs = tokenizer(text,
                             return_tensors="pt",
                             padding=True,
                             padding_side="left").to("cuda")
                             # Changed to be explicitly to cuda

#    for i in model_inputs:
#        print(model_inputs[i])

    print("input_ids.shape", model_inputs["input_ids"].shape)

    # Batch the inputs and calculate responses

    responses = [] # Should be in the same order as inputs
    # Are they though? Do an audit of this later.

    input_ids, attention_mask = model_inputs["input_ids"], model_inputs["attention_mask"]
    chunk_size = int(3061 / input_ids.shape[1])
    # 3061 is the biggest observed to run so far.
    # Bigger could be possible, but requires more testing.
    # In general setting this number higher should make the simulation run faster.
    # But it also risks overfilling the GPU's vRAM leading to crashes.

    assert chunk_size > 0, "One of the inputs to the model was too long to reliably fit."

    ii_chunks = input_ids.split(chunk_size, dim=0)
    am_chunks = attention_mask.split(chunk_size, dim=0)

    for ii_chunk, am_chunk in zip(ii_chunks, am_chunks):
        print("Chunk size: ", ii_chunk.shape)
        model_inputs["input_ids"] = ii_chunk
        model_inputs["attention_mask"] = am_chunk

        generated_ids = gen_model.generate(
            **model_inputs,
            max_new_tokens=512 
        )

        generated_ids = generated_ids[:, len(model_inputs[0]):] 
        # Think about this one a bit more to make sure its right.

        batched_responses = tokenizer.batch_decode(generated_ids,
                                                   skip_special_tokens=True)
        for response in batched_responses:
            responses.append(response)

#    for i in range(len(responses)):
#        print(f"### {prompt_tag} ---> {agents[i]}:\n")
#        print(responses[i], "\n")
#
    return(responses)


# The following function is a reusable version of the method shown in
# https://huggingface.co/Qwen/Qwen2.5-3B-Instruct
# Use the keywords "context" and "prompt" to avoid confusion.

def send_to_model(**kwargs):

    for k, v in kwargs.items():
        if k == "context":
            context = v
        elif k == "prompt":
            prompt = v 
        elif k == "agent":
            agent = v
        elif k == "prompt_tag":
            prompt_tag = v
        else:
            print("send_to_model does not regognise the kwarg ", k)
    
    messages = [
        {"role": "system", "content": context},
        {"role": "user", "content": prompt}
    ]

    text = tokenizer.apply_chat_template(
        messages,
        tokenize=False,
        add_generation_prompt=True
    )

    model_inputs = tokenizer([text], return_tensors="pt").to("cuda")
    # Changed to be explicitly to cuda

    generated_ids = gen_model.generate(
        **model_inputs,
        max_new_tokens=512
    )

    generated_ids = [
        output_ids[len(input_ids):] for input_ids, output_ids in zip(model_inputs.input_ids, generated_ids)
    ]

    response = tokenizer.batch_decode(generated_ids, skip_special_tokens=True)[0]

    print(f"### {prompt_tag} ---> {agent}:\n")
    print(response + "\n")

    return(response)

# TEST
# send_to_model(
#     agent = "agent_1",
#     context = "You are a helpful assistant.",
#     prompt = "Write a short poem."
# )

# Currently superfluous but keeping for later use.
def make_instruction_prompt(task_description):
    return f'Instruct: {task_description}\nQuery:'

# The method below is based on the functionality demonstrated in
# https://huggingface.co/Qwen/Qwen3-Embedding-0.6B

def get_embedding(**kwargs):
    for k, v in kwargs.items():
        if k == "poems":
            poems = v
        else:
            print(f"embed_poem does not recognise the kwarg {k}, did you mean poems?")
    
    embedding_instruction_prompt = make_instruction_prompt(
        "Given a poem, return a poem with the same topic."
    )

    if isinstance(poems, list):

        embeddings = []
        n_poems_skipped = 0
        for poem in poems:
            try:
                embeddings.append(embedding_model.encode(poem, prompt=embedding_instruction_prompt))
            except ValueError as error:
                print(f"Skipping a poem, error: {error}")
                n_poems_skipped += 1

        print(f"Embedding complete, skipped {n_poems_skipped} poems.")
        return(np.array(embeddings))

    else:

        embedding = embedding_model.encode(poems, prompt=embedding_instruction_prompt)
        return embedding

def get_similarity(poem_1, poem_2):
    return float(embedding_model.similarity(poem_1, poem_2))

# Similarity score to natural language
# The values are currently arbitrary and have been picked by guessing.
# Likewise the translation to natural language is based on guesswork.
def sim_to_nat_lang(similarity):
    if similarity > 0.97:
        return "This poem is the same as one you have seen before."
    elif similarity > 0.95:
        return "This poem is very similar to ones you have seen before."
    elif similarity > 0.87:
        return "This poem is similar to ones you have seen before."
    elif similarity > 0.83:
        return "This poem is new and exciting."
    elif similarity > 0.75:
        return "This poem is strange and unfamiliar."
    else:
        return "This poem is so new that it is strange and unpleasant."

## TEST
#poem_1 = send_to_model(
#    agent = "agent_1",
#    context = "You are a helpful assistant.",
#    prompt = "Write a short poem.",
#    prompt_tag = "POEM"
#)
#
#poem_2 = send_to_model(
#    agent = "agent_1",
#    context = "You are a helpful assistant.",
#    prompt = "Write a short poem.",
#    prompt_tag = "POEM"
#)
#
#embedding_1 = get_poem_embedding(poem = poem_1)
#embedding_2 = get_poem_embedding(poem = poem_2)
#
#print("Embedding_1: ", embedding_1)
#print("Embedding_1 type: ", type(embedding_1))
#
#print("Similarity of poem_1 to poem_1", 
#    embedding_model.similarity(embedding_1, embedding_1)
#)
#
#sim_between = embedding_model.similarity(embedding_1, embedding_2)
#
#print("Similarity of poem_1 to poem_2", sim_between)
#
#print("Converted to sentence: ", sim_score_to_nat_lang(sim_between))
