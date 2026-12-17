from Scripts.models import batch_send_to_model, send_to_model, get_embedding, get_similarity, sim_to_nat_lang
from Scripts.instructions import topic_aware_advice_instructions
from Scripts.instructions import good_poem_criteria_instructions
import datetime
import json

class Agent:

    def __init__(self, name):
        self.name = name
        self.benchmark = ""
        self.good_poem_criteria = []  
        self.poem_list = []
        self.reviews = {} # Dictionary of Day : [reviewlist pairs]
        self.advice = []
        self.known_poems = [] # Doesn't really serve a purpose currently
        self.known_poem_embeddings = []

    def export_format(self):
        export = []
        for poem in self.poem_list:
            export.append(
                    {"lines": poem.split("\n"), 
                     "topic": self.name
                    })

        return export

def run_test_with_batching(num_days, agents):
 
    # Load in the instructions:
    instructions = good_poem_criteria_instructions
 
    POEM_WRITING_INSTRUCTIONS = instructions["poem_writing"]
 
    POEM_REVIEWING_INSTRUCTIONS = instructions["poem_review"]
    UPDATE_POEM_CRITERIA_INSTRUCTIONS = instructions["update_poem_criteria"]
 
    agent_names = []
 
    for agent in agents:
 
        agent.good_poem_criteria.append(
                 "A good poem should create strong emotions in the reader. "
                 "It should be similar to previous poems but not too "
                 "similar. "
                 )
 
    # Iterate multiple days for the agents:
 
    for day in range(num_days):
        writing_contexts = []
        agent_list = []
 
        for agent in agents:
 
            # CONSTRUCT THE POEM GENERATING PROMPT
            writing_context = (f"{POEM_WRITING_INSTRUCTIONS}\n\n"
                               f"CRITERIA:\n\n"
                               f"{agent.good_poem_criteria[-1]}")
 
            writing_contexts.append(writing_context)
            agent_list.append(agent)
 
 #           print("Current citeria: \n", agent.good_poem_criteria[-1])
 
        # GENERATE A NEW POEM
        new_poems = batch_send_to_model(
                 agents=[agent.name for agent in agent_list],
                 prompt_tag="POEM",
                 contexts=writing_contexts,
                 prompts=["POEM"] * len(writing_contexts)
                 )
 
        for i in range(len(new_poems)):

            agent = agent_list[i]
            new_poem = new_poems[i]

            new_poem_embedding = get_embedding(poems=new_poem)
            agent.reviews[day] = []
 
            consensus = 0
            for critic in agents[agent]:
 
                # ANALYSE POEM EMBEDDING
                similarity = 0
 
                for old_embedding in critic.known_poem_embeddings:
 
                    candidate_sim = get_similarity(
                                        new_poem_embedding,
                                        old_embedding
                                    )
 
                    if candidate_sim > similarity:
                        similarity = candidate_sim
                        print("New similarity: ", similarity)
 
                print("\n")
 
                # REVIEW THE POEM
                review_prompt = (f"{new_poem}\n\nSimilarity to previous "
                                 f"poems: {similarity*100:3.0f}%")
 
                print(review_prompt)
 
                review_context = (f"{POEM_REVIEWING_INSTRUCTIONS}\n\n"
                                  f"{critic.good_poem_criteria[-1]}")
 
                review = send_to_model(
                    agent=critic.name,
                    prompt_tag="REVIEW",
                    context=review_context,
                    prompt=review_prompt
                )
 
                agent.reviews[day].append(review)
 
                if not (critic is agent):
                     critic.known_poems.append(new_poem)
                     critic.known_poem_embeddings.append(new_poem_embedding)
 
            # UPDATE AGENT MEMORY
            agent.poem_list.append(new_poem)
            agent.known_poems.append(new_poem)
            agent.known_poem_embeddings.append(new_poem_embedding)
 
        # UPDATE CRITERIA

        update_prompts = []

        for i in range(len(new_poems)):

            agent = agent_list[i]
            new_poem = new_poems[i]
 
            update_prompt = (f"{agent.good_poem_criteria[-1]}\n\n"
                             f"POEM:\n\n{new_poem}\n\n")
 
            for review in agent.reviews[day]:
                update_prompt += f"REVIEW: {review}\n\n"

            update_prompts.append(update_prompt) 
 
        new_criterias = batch_send_to_model(
            agents=[agent.name for agent in agent_list],
            prompt_tag="UPDATE",
            contexts=UPDATE_POEM_CRITERIA_INSTRUCTIONS * len(update_prompts),
            prompts=update_prompts
        )

        for i in range(len(new_poems)):

            agent = agent_list[i]
            new_criteria = new_criterias[i]
 
            agent.good_poem_criteria.append(new_criteria)
 
    x = datetime.datetime.now()
    time_stamp = x.strftime("%b-%d-%H:%M")
 
    # Remember that paths are relative to experiment.py (when run from there)
    file_location = f"Poems/good_poem_criteria_{time_stamp}.json"
 
    combined_export_list = []
    for agent in agents.keys():
        combined_export_list += (agent.export_format())
 
    with open(file_location, "w") as file:
        json.dump(combined_export_list, file)
 
    return file_location

def run_agent_good_poem_definition_test(num_days, agents):

    # Load in the instructions:
    instructions = good_poem_criteria_instructions

    POEM_WRITING_INSTRUCTIONS = instructions["poem_writing"]

    POEM_REVIEWING_INSTRUCTIONS = instructions["poem_review"]
    UPDATE_POEM_CRITERIA_INSTRUCTIONS = instructions["update_poem_criteria"]

    for agent in agents:

        agent.good_poem_criteria.append(
                "A good poem should create strong emotions in the reader. "
                "It should be similar to previous poems but not too "
                "similar. "
                )

    # Iterate multiple days for the agents:

    for day in range(num_days):
        for agent in agents:

            # CONSTRUCT THE POEM GENERATING PROMPT
            writing_context = (f"{POEM_WRITING_INSTRUCTIONS}\n\n"
                               f"CRITERIA:\n\n"
                               f"{agent.good_poem_criteria[-1]}")

#            print("Current citeria: \n", agent.good_poem_criteria[-1])

            # GENERATE A NEW POEM
            new_poem = send_to_model(
                           agent=agent.name,
                           prompt_tag="POEM",
                           context=writing_context,
                           prompt="POEM",
                       )

            new_poem_embedding = get_embedding(poems=new_poem)
            agent.reviews[day] = []

            consensus = 0
            for critic in agents[agent]:

                # ANALYSE POEM EMBEDDING
                similarity = 0

                for old_embedding in critic.known_poem_embeddings:

                    candidate_sim = get_similarity(
                                        new_poem_embedding,
                                        old_embedding
                                    )

                    if candidate_sim > similarity:
                        similarity = candidate_sim
                        print("New similarity: ", similarity)

                print("\n")

                # REVIEW THE POEM
                review_prompt = (f"{new_poem}\n\nSimilarity to previous "
                                 f"poems: {similarity*100:3.0f}%")

                print(review_prompt)

                review_context = (f"{POEM_REVIEWING_INSTRUCTIONS}\n\n"
                                  f"{critic.good_poem_criteria[-1]}")

                review = send_to_model(
                    agent=critic.name,
                    prompt_tag="REVIEW",
                    context=review_context,
                    prompt=review_prompt
                )

                agent.reviews[day].append(review)

                if not (critic is agent):
                    critic.known_poems.append(new_poem)
                    critic.known_poem_embeddings.append(new_poem_embedding)

            # UPDATE AGENT MEMORY
            agent.poem_list.append(new_poem)
            agent.known_poems.append(new_poem)
            agent.known_poem_embeddings.append(new_poem_embedding)

            # UPDATE CRITERIA

            update_prompt = (f"{agent.good_poem_criteria[-1]}\n\n"
                             f"POEM:\n\n{new_poem}\n\n")

            for review in agent.reviews[day]:
                update_prompt += f"REVIEW: {review}\n\n"

            new_criteria = send_to_model(
                agent=agent.name,
                prompt_tag="UPDATE",
                context=UPDATE_POEM_CRITERIA_INSTRUCTIONS,
                prompt=update_prompt
            )

            agent.good_poem_criteria.append(new_criteria)

    x = datetime.datetime.now()
    time_stamp = x.strftime("%b-%d-%H:%M")

    # Remember that paths are relative to experiment.py (when run from there)
    file_location = f"Poems/good_poem_criteria_{time_stamp}.json"

    combined_export_list = []
    for agent in agents.keys():
        combined_export_list += (agent.export_format())

    with open(file_location, "w") as file:
        json.dump(combined_export_list, file)

    return file_location


def run_agent_self_advice_test(num_days, agents, initial_poem):

    # Load in the instructions:
    instructions = topic_aware_advice_instructions
    
    POEM_WRITING_INSTRUCTIONS_PART_1 = instructions["poem_writing_part_1"]
    POEM_WRITING_INSTRUCTIONS_PART_2 = instructions["poem_writing_part_2"]

    POEM_WRITING_INSTRUCTIONS = (f"{POEM_WRITING_INSTRUCTIONS_PART_1}\n\n"
                                 f"{initial_poem}\n\n"
                                 f"{POEM_WRITING_INSTRUCTIONS_PART_2}")

    POEM_REVIEWING_INSTRUCTIONS = instructions["poem_review"]
    POEM_ADVICE_INSTRUCTIONS = instructions["poem_advice"]

    for agent in agents:

        # All agents start off knowing the initial poem and also 
        # the embedding of the initial poem.
        agent.benchmark = initial_poem
        agent.known_poems.append(initial_poem)
        agent.known_poem_embeddings.append(get_embedding(poems=initial_poem))


    # Iterate multiple days for the agents:

    for day in range(num_days):
        for agent in agents.keys():

            # EVERY 3 DAYS GENERATE NEW ADVICE
            if day > 0 and day % 3 == 0:

                advice_prompt = ""

                for poem_num in range(day)[-3:]:
                    assert poem_num + 4 > day
                    advice_prompt += f"POEM:\n{agent.poem_list[poem_num]}\n\n"

                    for i in range(3):
                        for review in agent.reviews[day - 1 - i]:
                            advice_prompt += f"REVIEW:\n{review}\n\n"

                advice = send_to_model(
                            agent=agent.name,
                            prompt_tag="ADVICE",
                            context=POEM_ADVICE_INSTRUCTIONS,
                            prompt = advice_prompt
                        )

                agent.advice.append(advice)

            # CONSTRUCT THE POEM GENERATING PROMPT
            poem_writing_instructions = (
                                 f"{POEM_WRITING_INSTRUCTIONS_PART_1}\n\n"
                                 f"{agent.benchmark}\n\n"
                                 f"{POEM_WRITING_INSTRUCTIONS_PART_2}"
                                 )
            context = poem_writing_instructions + "\n\n"

            if agent.advice:

                context += ("The following are pieces of advice to consider "
                           "when writing your new poem: \n\n")

                for advice in agent.advice[-3:]:
                    context += "ADVICE: " + advice + "\n\n"

            print("Context: \n", context)

            # GENERATE A NEW POEM
            new_poem = send_to_model(
                           agent=agent.name,
                           prompt_tag="POEM",
                           context=context,
                           prompt="POEM",
                       )

            new_poem_embedding = get_embedding(poems=new_poem)
            agent.reviews[day] = []

            consensus = 0
            for critic in agents[agent]:

                # ANALYSE POEM EMBEDDING
                similarity = 0

                for old_embedding in critic.known_poem_embeddings:

                    candidate_sim = get_similarity(
                                        new_poem_embedding,
                                        old_embedding
                                    )

                    if candidate_sim > similarity:
                        similarity = candidate_sim
                        print("New similarity: ", similarity)

                print("\n")

                # REVIEW THE POEM
                review_prompt = new_poem + "\n\n" + sim_to_nat_lang(similarity)

                review = send_to_model(
                    agent=critic.name,
                    prompt_tag="REVIEW",
                    context=POEM_REVIEWING_INSTRUCTIONS,
                    prompt=review_prompt
                )

                if int(review[2]) > 7 and int(review[2]) < 11:
                    consensus += 1
                    
                agent.reviews[day].append(review)

                if not (critic is agent):
                    critic.known_poems.append(new_poem)
                    critic.known_poem_embeddings.append(new_poem_embedding)

            if consensus == len(agents[agent]):
                print(f"All {len(agents[agent])} critics agree on this poem")
                agent.benchmark = new_poem

            # UPDATE AGENT MEMORY
            agent.poem_list.append(new_poem)
            agent.known_poems.append(new_poem)
            agent.known_poem_embeddings.append(new_poem_embedding)

    x = datetime.datetime.now()
    time_stamp = x.strftime("%b-%d-%H:%M")

    # Remember that paths are relative to experiment.py (when run from there)
    file_location = f"Poems/self_advice_{time_stamp}.json"

    combined_export_list = []
    for agent in agents.keys():
        combined_export_list += (agent.export_format())

    with open(file_location, "w") as file:
        json.dump(combined_export_list, file)

    return file_location

