import pandas as pd
import numpy as np
from db import get_connection
from recommender import recommend, recommend_for_user

def fetch_ground_truth():
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT user_id, product_id FROM user_activity")
    activity = cursor.fetchall()
    cursor.execute("SELECT user_id, product_id, rating FROM product_reviews WHERE rating >= 4")
    reviews = cursor.fetchall()
    conn.close()
    
    combined = []
    for a in activity:
        combined.append({'user_id': a['user_id'], 'product_id': a['product_id']})
    for r in reviews:
        combined.append({'user_id': r['user_id'], 'product_id': r['product_id']})
        
    df = pd.DataFrame(combined).drop_duplicates()
    return df

def calculate_metrics_at_k(k=4):
    df_truth = fetch_ground_truth()
    if df_truth.empty:
        print("Not enough interaction data for evaluation.")
        return
        
    users = df_truth['user_id'].unique()
    
    precisions = []
    recalls = []
    hits = []
    reciprocal_ranks = []
    
    for uid in users:
        actual_items = set(df_truth[df_truth['user_id'] == uid]['product_id'].tolist())
        if not actual_items:
            continue
            
        recs = recommend_for_user(uid)
        rec_ids = [item['id'] for item in recs[:k]]
        
        if not rec_ids:
            last_item = list(actual_items)[0]
            cb_recs = recommend(last_item)
            rec_ids = [item['id'] for item in cb_recs[:k]]
            
        if not rec_ids:
            continue
            
        hits_count = len(set(rec_ids).intersection(actual_items))
        
        precision = hits_count / float(k)
        recall = hits_count / float(len(actual_items))
        hit = 1 if hits_count > 0 else 0
        
        rr = 0
        for rank, p_id in enumerate(rec_ids, start=1):
            if p_id in actual_items:
                rr = 1.0 / rank
                break
                
        precisions.append(precision)
        recalls.append(recall)
        hits.append(hit)
        reciprocal_ranks.append(rr)
        
    print("=" * 40)
    print(f"EVALUATION METRICS SUMMARY (Top-{k})")
    print("=" * 40)
    print(f"Mean Precision@{k}: {np.mean(precisions) * 100:.2f}%")
    print(f"Mean Recall@{k}:    {np.mean(recalls) * 100:.2f}%")
    print(f"Hit Rate@{k}:       {np.mean(hits) * 100:.2f}%")
    print(f"MRR@{k}:            {np.mean(reciprocal_ranks):.4f}")
    print("=" * 40)

if __name__ == '__main__':
    calculate_metrics_at_k(k=4)