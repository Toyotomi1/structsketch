from flask import Flask, render_template, request, jsonify, send_file
from huggingface_hub import InferenceClient
import requests
import os
import re
from io import StringIO

app = Flask(__name__)

def generate_with_ai(description):
    """Use Hugging Face AI to generate Mermaid diagram code"""
    api_token = os.environ.get('HUGGINGFACE_API_TOKEN')
    if not api_token:
        return None
    
    prompt = f"""You are a Mermaid.js diagram generator. Generate ONLY valid Mermaid.js code for the following data structure description. 
Do not include any explanations, markdown formatting, or code blocks - just the raw Mermaid code.

Description: {description}

Rules:
- For linked lists: use "graph LR" with nodes connected by arrows
- For stacks: use "flowchart TD" with vertical arrangement
- For queues: use "flowchart LR" with horizontal arrangement  
- For binary trees: use "flowchart TD" with parent-child connections
- For graphs: use "graph TD" or "graph LR" with appropriate edges
- Add colorful styling with fill colors like #4FD1C5, #4299E1, #ED8936, #9F7AEA, #48BB78

Mermaid code:"""
    
    models_to_try = [
        "meta-llama/Llama-3.2-3B-Instruct",
        "HuggingFaceH4/zephyr-7b-beta",
        "microsoft/Phi-3-mini-4k-instruct",
    ]
    
    for model in models_to_try:
        try:
            client = InferenceClient(token=api_token)
            messages = [
                {
                    "role": "user",
                    "content": prompt
                }
            ]
            
            response = client.chat_completion(
                messages=messages,
                model=model,
                max_tokens=500,
                temperature=0.3
            )
            
            result = response.choices[0].message.content.strip()
            
            if result.startswith('```'):
                lines = result.split('\n')
                if lines[0].startswith('```'):
                    lines = lines[1:]
                if lines and lines[-1].strip() == '```':
                    lines = lines[:-1]
                result = '\n'.join(lines)
            
            if result and any(keyword in result.lower() for keyword in ['graph', 'flowchart', 'sequencediagram', 'classdiagram']):
                print(f"AI generation succeeded with model: {model}")
                return result
                
        except Exception as e:
            print(f"AI generation failed with {model}: {e}")
            continue
    
    return None

def extract_numbers_and_words(description):
    """Smart extraction of numbers, words, and arrays"""
    desc = description

    # First, try to extract arrays from brackets
    arrays = []
    array_patterns = [
        r'\[([\d\s,]+)\]',  # [1, 2, 3]
        r'array\s+of\s+\[([\d\s,]+)\]',  # array of [1, 2, 3]
        r'values?\s*:\s*\[([\d\s,]+)\]',  # values: [1, 2, 3]
        r'numbers?\s*:\s*\[([\d\s,]+)\]',  # numbers: [1, 2, 3]
    ]

    for pattern in array_patterns:
        matches = re.findall(pattern, desc, re.IGNORECASE)
        for match in matches:
            numbers = [int(n.strip()) for n in match.split(',') if n.strip().isdigit()]
            if numbers:
                arrays.append(numbers)

    if arrays:
        return arrays[0], [], "array"

    # Extract individual numbers mentioned
    numbers = []
    # Look for patterns like "nodes 10, 20, 30" or "values 10 20 30"
    number_patterns = [
        r'(?:nodes?|values?|elements?|numbers?)\s*(?:are|:)?\s*([\d\s,]+)',  # nodes: 10, 20, 30
        r'(?:pushing|push|adding|add)\s+([\d\s,]+)',  # pushing 10, 20, 30
        r'(?:enqueue|enqueuing)\s+([\d\s,]+)',  # enqueue 10, 20, 30
        r'\b(\d+)\s*(?:and|,|\s)\s*(\d+)\s*(?:and|,|\s)\s*(\d+)',  # 10, 20, and 30
        r'\b(\d+)\s+(\d+)\s+(\d+)',  # 10 20 30
    ]

    for pattern in number_patterns:
        matches = re.findall(pattern, desc, re.IGNORECASE)
        for match in matches:
            if isinstance(match, tuple):
                for num in match:
                    if num.strip().isdigit():
                        numbers.append(int(num.strip()))
            else:
                extracted = re.findall(r'\d+', match)
                numbers.extend([int(n) for n in extracted])
        if numbers:
            break

    # Fallback: extract all standalone numbers
    if not numbers:
        all_numbers = re.findall(r'\b\d+\b', desc)
        numbers = [int(n) for n in all_numbers[:8]]  # Limit to 8 numbers
    
    # Remove duplicates while preserving order
    seen = set()
    unique_numbers = []
    for n in numbers:
        if n not in seen:
            seen.add(n)
            unique_numbers.append(n)
    numbers = unique_numbers

    # Extract node labels/names (A, B, C or custom names)
    words = []
    # Look for patterns like "nodes A, B, C" or "A -> B -> C"
    word_patterns = [
        r'(?:nodes?|vertices)\s+(?:are|:)?\s*([A-Z][A-Za-z]*(?:\s*,\s*[A-Z][A-Za-z]*)*)',  # nodes: A, B, C
        r'([A-Z])\s*(?:->|>)\s*([A-Z])\s*(?:->|>)\s*([A-Z])',  # A -> B -> C
        r'\b([A-Z][A-Za-z]*)\b(?:\s+and\s+\b([A-Z][A-Za-z]*)\b)?',  # Apple and Banana
    ]

    for pattern in word_patterns:
        matches = re.findall(pattern, desc)
        for match in matches:
            if isinstance(match, tuple):
                words.extend([m.strip() for m in match if m.strip()])
            else:
                words.append(match.strip())

    # If no words found, use default A, B, C...
    if not words:
        words = [chr(65 + i) for i in range(min(8, max(4, len(numbers))))]

    return numbers, words, "normal"

def detect_structure_type(description):
    """Determine what type of data structure is being described"""
    desc_lower = description.lower()

    # Check in order of specificity
    if 'doubly linked list' in desc_lower:
        return 'doubly_linked_list'
    elif 'circular linked list' in desc_lower:
        return 'circular_linked_list'
    elif 'linked list' in desc_lower:
        return 'linked_list'

    if 'binary search tree' in desc_lower or 'bst' in desc_lower:
        return 'binary_search_tree'
    elif 'avl tree' in desc_lower:
        return 'avl_tree'
    elif 'binary tree' in desc_lower or 'tree' in desc_lower:
        return 'binary_tree'

    if 'max heap' in desc_lower:
        return 'max_heap'
    elif 'min heap' in desc_lower:
        return 'min_heap'
    elif 'heap' in desc_lower:
        return 'heap'

    if 'hash table' in desc_lower or 'hash' in desc_lower:
        return 'hash_table'

    if 'stack' in desc_lower:
        return 'stack'

    if 'queue' in desc_lower or 'enqueue' in desc_lower or 'dequeue' in desc_lower:
        return 'queue'

    if 'graph' in desc_lower:
        if 'directed' in desc_lower:
            return 'directed_graph'
        elif 'weighted' in desc_lower:
            return 'weighted_graph'
        else:
            return 'graph'

    if 'array' in desc_lower:
        return 'array'

    if 'bubble sort' in desc_lower:
        return 'bubble_sort'
    elif 'merge sort' in desc_lower:
        return 'merge_sort'
    elif 'sort' in desc_lower:
        return 'sort'

    return 'generic'

def generate_mermaid_code(description):
    """
    Generate Mermaid.js code from description
    Now with much better parsing!
    """
    # Detect what structure we're dealing with
    structure_type = detect_structure_type(description)

    # Extract numbers and words
    numbers, words, extraction_type = extract_numbers_and_words(description)

    # If no numbers extracted, use sensible defaults
    if not numbers:
        if structure_type in ['linked_list', 'doubly_linked_list', 'circular_linked_list']:
            numbers = [10, 20, 30, 40]
        elif structure_type == 'stack':
            numbers = [30, 20, 10]
        elif structure_type == 'queue':
            numbers = [5, 15, 25]
        elif structure_type in ['binary_tree', 'binary_search_tree']:
            numbers = [50, 30, 70, 20, 40, 60, 80]
        elif structure_type == 'array':
            numbers = [45, 12, 88, 33, 67]
        elif 'sort' in structure_type:
            numbers = [64, 34, 25, 12, 22, 11]
        else:
            numbers = [1, 2, 3, 4, 5]

    # Limit numbers based on structure
    if structure_type in ['linked_list', 'doubly_linked_list', 'circular_linked_list']:
        numbers = numbers[:5]
        words = words[:5] if len(words) >= 5 else [chr(65 + i) for i in range(len(numbers))]
    elif structure_type in ['stack', 'queue']:
        numbers = numbers[:4]
    elif structure_type in ['binary_tree', 'binary_search_tree']:
        numbers = numbers[:7]
    elif structure_type == 'array':
        numbers = numbers[:8]

    # Generate diagram based on structure type
    if structure_type == 'linked_list':
        return generate_linked_list(numbers, words, False, False)
    elif structure_type == 'doubly_linked_list':
        return generate_linked_list(numbers, words, True, False)
    elif structure_type == 'circular_linked_list':
        return generate_linked_list(numbers, words, False, True)
    elif structure_type in ['binary_tree', 'binary_search_tree', 'avl_tree']:
        return generate_binary_tree(numbers, structure_type)
    elif structure_type == 'stack':
        return generate_stack(numbers, description)
    elif structure_type == 'queue':
        return generate_queue(numbers, description)
    elif structure_type == 'array':
        return generate_array(numbers)
    elif 'sort' in structure_type:
        return generate_sorting(numbers, structure_type)
    elif structure_type in ['graph', 'directed_graph', 'weighted_graph']:
        return generate_graph(numbers, words, structure_type)
    elif 'heap' in structure_type:
        return generate_heap(numbers, structure_type)
    elif structure_type == 'hash_table':
        return generate_hash_table(description)
    else:
        return generate_generic_flowchart(description)

# --- Specific generator functions ---

def generate_linked_list(numbers, words, is_doubly=False, is_circular=False):
    """Generate linked list diagram"""
    if len(words) < len(numbers):
        words = [chr(65 + i) for i in range(len(numbers))]

    mermaid = "graph LR\n"

    # Add nodes
    for i, (word, num) in enumerate(zip(words, numbers)):
        mermaid += f"    {word}[{word}: {num}]\n"

    # Add connections
    for i in range(len(words) - 1):
        if is_doubly:
            mermaid += f"    {words[i]} <--> {words[i+1]}\n"
        else:
            mermaid += f"    {words[i]} --> {words[i+1]}\n"

    # Add circular connection if needed
    if is_circular and len(words) > 1:
        if is_doubly:
            mermaid += f"    {words[-1]} <--> {words[0]}\n"
        else:
            mermaid += f"    {words[-1]} --> {words[0]}\n"

    # Add styling
    colors = ['#4FD1C5', '#4299E1', '#ED8936', '#9F7AEA', '#F687B3']
    for i, word in enumerate(words):
        mermaid += f"    style {word} fill:{colors[i % len(colors)]},stroke:#2D3748\n"

    return mermaid

def generate_stack(numbers, description):
    """Generate stack diagram"""
    desc_lower = description.lower()

    # Check for push/pop operations
    push_nums = []
    if 'push' in desc_lower:
        # Try to extract pushed numbers - look for sequences like "pushing 100 then 200 then 300"
        # First try to find a sequence after push/pushing
        sequence_match = re.search(r'push(?:ing)?\s+([\d\s,then]+)', desc_lower)
        if sequence_match:
            # Extract all numbers from the matched sequence
            push_nums = [int(n) for n in re.findall(r'\d+', sequence_match.group(1))]
        
        # If no sequence found, try individual push patterns
        if not push_nums:
            push_matches = re.findall(r'push(?:ing)?\s+(\d+)', desc_lower)
            push_nums = [int(m) for m in push_matches]

    if push_nums:
        stack_numbers = push_nums[:8]
    else:
        stack_numbers = numbers[:8] if numbers else [30, 20, 10]

    mermaid = "flowchart TD\n"
    mermaid += "    subgraph Stack\n"
    mermaid += "        direction TB\n"

    for num in reversed(stack_numbers):  # Stack shows top to bottom
        mermaid += f"        {num}[{num}]\n"

    mermaid += "    end\n\n"
    mermaid += "    Push[Push Operation] --> Stack\n"

    if 'pop' in desc_lower:
        mermaid += f"    Stack --> Pop[Pop: {stack_numbers[-1] if stack_numbers else 'value'}]\n"

    return mermaid

def generate_queue(numbers, description):
    """Generate queue diagram"""
    desc_lower = description.lower()

    # Check for enqueue operations
    enqueue_nums = []
    if 'enqueue' in desc_lower:
        enqueue_matches = re.findall(r'enqueue\s+(\d+)', desc_lower)
        enqueue_nums = [int(m) for m in enqueue_matches]

    if enqueue_nums:
        queue_numbers = enqueue_nums[:4]
    else:
        queue_numbers = numbers[:4] if numbers else [5, 15, 25, 35]

    mermaid = "flowchart LR\n"
    mermaid += "    subgraph Queue\n"
    mermaid += "        direction LR\n"

    for i, num in enumerate(queue_numbers):
        mermaid += f"        {num}[{num}]"
        if i < len(queue_numbers) - 1:
            mermaid += " --> "

    mermaid += "\n    end\n\n"
    mermaid += "    Enqueue[Enqueue] --> Queue\n"

    if 'dequeue' in desc_lower or 'pop' in desc_lower:
        mermaid += f"    Queue --> Dequeue[Dequeue: {queue_numbers[0] if queue_numbers else 'value'}]\n"

    return mermaid

def generate_binary_tree(numbers, tree_type):
    """Generate binary tree diagram"""
    # Ensure we have at least 3 numbers
    if len(numbers) < 3:
        numbers = numbers + [50, 30, 70, 20, 40, 60, 80][len(numbers):7]

    mermaid = "flowchart TD\n"

    # Root level
    mermaid += f"    Root[Root: {numbers[0]}] --> Left[Left: {numbers[1] if len(numbers) > 1 else 'L'}]\n"
    mermaid += f"    Root --> Right[Right: {numbers[2] if len(numbers) > 2 else 'R'}]\n"

    # Second level (left children)
    if len(numbers) > 3:
        mermaid += f"    Left --> LL[L-Left: {numbers[3]}]\n"
    if len(numbers) > 4:
        mermaid += f"    Left --> LR[L-Right: {numbers[4]}]\n"

    # Second level (right children)
    if len(numbers) > 5:
        mermaid += f"    Right --> RL[R-Left: {numbers[5]}]\n"
    if len(numbers) > 6:
        mermaid += f"    Right --> RR[R-Right: {numbers[6]}]\n"

    # Add styling
    mermaid += f"\n    style Root fill:#ED8936,stroke:#2D3748"
    if len(numbers) > 1:
        mermaid += f"\n    style Left fill:#48BB78,stroke:#2D3748"
    if len(numbers) > 2:
        mermaid += f"\n    style Right fill:#4299E1,stroke:#2D3748"

    return mermaid

def generate_array(numbers):
    """Generate array diagram"""
    mermaid = "flowchart LR\n"
    mermaid += "    subgraph Array\n"
    mermaid += "        direction LR\n"

    for i, num in enumerate(numbers):
        mermaid += f"        Cell{i}[Index {i}: {num}]"
        if i < len(numbers) - 1:
            mermaid += " --> "

    mermaid += "\n    end\n"
    mermaid += "    style Array fill:#F7FAFC,stroke:#2D3748,stroke-width:3px"

    return mermaid

def generate_sorting(numbers, sort_type):
    """Generate sorting algorithm visualization"""
    if not numbers:
        numbers = [64, 34, 25, 12, 22, 11]

    sorted_nums = sorted(numbers)

    if 'bubble' in sort_type:
        mermaid = "flowchart TD\n"
        mermaid += f'    Start["Bubble Sort on: {", ".join(str(n) for n in numbers)}"] --> Step1["Compare & swap adjacent elements"]\n'
        mermaid += f'    Step1 --> Step2["First pass complete: {", ".join(str(n) for n in [numbers[1], numbers[0]] + numbers[2:])}"]\n'
        mermaid += f'    Step2 --> Step3["Second pass..."]\n'
        mermaid += f'    Step3 --> Step4["Sorted: {", ".join(str(n) for n in sorted_nums)}"]\n'
    else:
        mermaid = "flowchart TD\n"
        mermaid += f'    Start["Sorting: {", ".join(str(n) for n in numbers)}"] --> Step1["Process elements"]\n'
        mermaid += f'    Step1 --> Step2["Rearrange based on algorithm"]\n'
        mermaid += f'    Step2 --> Step3["Final arrangement"]\n'
        mermaid += f'    Step3 --> Step4["Sorted: {", ".join(str(n) for n in sorted_nums)}"]\n'

    return mermaid

def generate_graph(numbers, words, graph_type):
    """Generate graph diagram"""
    if len(words) < 4:
        words = ['A', 'B', 'C', 'D', 'E'][:max(4, len(numbers))]

    mermaid = "graph TD\n" if 'directed' in graph_type else "graph\n"

    # Create nodes
    for i, word in enumerate(words[:5]):
        mermaid += f"    {word}(({word}))\n"

    # Create edges
    if 'directed' in graph_type:
        mermaid += f"    {words[0]} --> {words[1]}\n"
        mermaid += f"    {words[1]} --> {words[2]}\n"
        mermaid += f"    {words[2]} --> {words[3]}\n"
        if len(words) > 4:
            mermaid += f"    {words[3]} --> {words[4]}\n"
            mermaid += f"    {words[4]} --> {words[0]}\n"
        else:
            mermaid += f"    {words[3]} --> {words[0]}\n"
    else:
        mermaid += f"    {words[0]} --- {words[1]}\n"
        mermaid += f"    {words[1]} --- {words[2]}\n"
        mermaid += f"    {words[2]} --- {words[3]}\n"
        mermaid += f"    {words[3]} --- {words[0]}\n"
        if len(words) > 4:
            mermaid += f"    {words[1]} --- {words[4]}\n"

    # Add styling
    colors = ['#9F7AEA', '#ED8936', '#48BB78', '#4299E1', '#F687B3']
    for i, word in enumerate(words[:5]):
        mermaid += f"    style {word} fill:{colors[i % len(colors)]}\n"

    return mermaid

def generate_heap(numbers, heap_type):
    """Generate heap diagram"""
    if len(numbers) < 7:
        numbers = numbers + [100, 88, 96, 72, 84, 90, 68][len(numbers):7]

    heap_label = "Max Heap" if 'max' in heap_type else "Min Heap"

    mermaid = f"flowchart TD\n"
    mermaid += f"    Root[{heap_label}: {numbers[0]}] --> L1[Left: {numbers[1]}]\n"
    mermaid += f"    Root --> R1[Right: {numbers[2]}]\n"

    if len(numbers) > 3:
        mermaid += f"    L1 --> LL[L-Left: {numbers[3]}]\n"
    if len(numbers) > 4:
        mermaid += f"    L1 --> LR[L-Right: {numbers[4]}]\n"
    if len(numbers) > 5:
        mermaid += f"    R1 --> RL[R-Left: {numbers[5]}]\n"
    if len(numbers) > 6:
        mermaid += f"    R1 --> RR[R-Right: {numbers[6]}]\n"

    return mermaid

def generate_hash_table(description):
    """Generate hash table diagram"""
    # Try to extract key-value pairs
    kv_pairs = []
    patterns = [
        r'(\w+)\s*[=:>]\s*(\d+)',
        r'(\w+)\s+(\d+)',
    ]

    for pattern in patterns:
        matches = re.findall(pattern, description, re.IGNORECASE)
        kv_pairs.extend([(k, v) for k, v in matches[:4]])

    if not kv_pairs:
        kv_pairs = [('apple', 10), ('banana', 20), ('cherry', 30), ('date', 40)]

    mermaid = "flowchart TD\n"
    mermaid += "    subgraph HashTable\n"

    for i, (key, value) in enumerate(kv_pairs):
        mermaid += f"        Bucket{i}[{key}: {value}]\n"

    mermaid += "    end\n"
    mermaid += "    style HashTable fill:#F7FAFC,stroke:#2D3748,stroke-width:2px"

    return mermaid

def generate_generic_flowchart(description):
    """Generate generic flowchart for unrecognized input"""
    return """graph TD
    Start[Start: Input Received] --> Parse[Parse Description]
    Parse --> Identify[Identify Structure]
    Identify --> Generate[Generate Diagram]
    Generate --> Display[Display Result]

    style Start fill:#4FD1C5
    style Parse fill:#ED8936
    style Identify fill:#4299E1
    style Generate fill:#48BB78
    style Display fill:#9F7AEA"""

# REST OF YOUR CODE REMAINS THE SAME...
@app.route('/')
def home():
    """Render the main page"""
    return render_template('index.html')

@app.route('/api/generate', methods=['POST'])
def api_generate():
    """API endpoint to generate diagram"""
    try:
        data = request.json
        description = data.get('description', '').strip()

        if not description:
            return jsonify({
                'error': 'Please provide a description',
                'suggestion': 'Try: "Draw a linked list with nodes A, B, C"'
            }), 400

        # Generate Mermaid code
        mermaid_code = generate_mermaid_code(description)

        return jsonify({
            'success': True,
            'mermaidCode': mermaid_code,
            'description': description
        })

    except Exception as e:
        return jsonify({
            'error': 'Failed to generate diagram',
            'message': str(e)
        }), 500

@app.route('/api/download', methods=['POST'])
def api_download():
    """Download Mermaid code as .txt file"""
    try:
        data = request.json
        code = data.get('code', '')
        filename = data.get('filename', 'diagram.mmd')

        # Create a file-like object
        file_stream = StringIO(code)
        file_stream.seek(0)

        return send_file(
            file_stream,
            as_attachment=True,
            download_name=filename,
            mimetype='text/plain'
        )

    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/ai-generate', methods=['POST'])
def ai_generate():
    """Use Hugging Face AI to generate diagrams with fallback to pattern matching"""
    try:
        data = request.json
        description = data.get('description', '').strip()

        if not description:
            return jsonify({
                'error': 'Please provide a description',
                'suggestion': 'Try: "Draw a linked list with nodes 10, 20, 30"'
            }), 400

        ai_result = generate_with_ai(description)
        
        if ai_result:
            return jsonify({
                'success': True,
                'mermaidCode': ai_result,
                'description': description,
                'source': 'ai'
            })
        else:
            mermaid_code = generate_mermaid_code(description)
            return jsonify({
                'success': True,
                'mermaidCode': mermaid_code,
                'description': description,
                'source': 'pattern_matching',
                'note': 'AI generation unavailable, used pattern matching instead'
            })

    except Exception as e:
        return jsonify({
            'error': 'Failed to generate diagram',
            'message': str(e)
        }), 500

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)