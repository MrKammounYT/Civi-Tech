import json

with open('safety_first_ai.ipynb', 'r', encoding='utf-8') as f:
    nb = json.load(f)

save_cell = {
    'cell_type': 'code',
    'execution_count': None,
    'id': 'save-xgboost-model',
    'metadata': {},
    'outputs': [],
    'source': [
        'import pickle, os\n',
        'os.makedirs("models", exist_ok=True)\n',
        'with open("models/xgboost_model.pkl", "wb") as f:\n',
        '    pickle.dump(xgb_model, f)\n',
        'print("Model saved to models/xgboost_model.pkl")'
    ]
}

nb['cells'].append(save_cell)

with open('safety_first_ai.ipynb', 'w', encoding='utf-8') as f:
    json.dump(nb, f, indent=1, ensure_ascii=False)

with open('result.txt', 'w') as f:
    f.write(f"Total cells: {len(nb['cells'])}\n")
    f.write("Last cell source:\n")
    f.write(''.join(nb['cells'][-1]['source']))
