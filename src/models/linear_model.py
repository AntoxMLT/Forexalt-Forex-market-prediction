import pandas as pd
import numpy as np
import pickle
from statsmodels.tsa.stattools import adfuller
from sklearn.linear_model import LinearRegression
from sklearn.metrics import r2_score
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import Pipeline
from sklearn.compose import ColumnTransformer
from pathlib import Path

# --- FONCTION 1 : PRÉPARATION DES DONNÉES DE BASE ---

# --- FONCTION 1 : PRÉPARATION DES DONNÉES DE BASE (CORRIGÉE) ---

def prepare_monthly_data(df_raw: pd.DataFrame) -> pd.DataFrame:
    """
    Agrège les données quotidiennes brutes en un DataFrame mensuel 
    transformé et laggué.
    """
    print("1. Préparation des données mensuelles...")
    
    # --- CORRECTION ---
    # S'assurer que 'date' est l'index ET un DatetimeIndex
    
    # 1. Vérifier si 'date' est une colonne
    if 'date' in df_raw.columns:
        print("   -> Colonne 'date' trouvée. Conversion en DatetimeIndex.")
        # 2. Convertir la colonne 'date' en datetime
        df_raw['date'] = pd.to_datetime(df_raw['date'])
        # 3. La définir comme index
        df_raw = df_raw.set_index('date')
    
    # 4. Si l'index n'est toujours pas un DatetimeIndex (cas où 'date' était déjà l'index mais de type objet)
    elif not isinstance(df_raw.index, pd.DatetimeIndex):
        print("   -> Index n'est pas un DatetimeIndex. Tentative de conversion...")
        df_raw.index = pd.to_datetime(df_raw.index)
    
    # --- FIN DE LA CORRECTION ---

    # --- A. Cible (Y) ---
    # Correction du FutureWarning: 'M' est remplacé par 'ME' (Month End)
    eurusd_monthly = df_raw['EURUSD'].resample('ME').last()

    # 2. Calculer le rendement en pourcentage
    y_target = eurusd_monthly.pct_change(1).rename('r_t')


    # --- B. Features (X) : Transformées et Agrégées ---

    # 1. SPREAD D'INFLATION
    us_cpi_monthly = df_raw['US_CPI'].resample('ME').last()
    eu_cpi_monthly = df_raw['EU_CPI'].resample('ME').last()
    us_inflation_yoy = (us_cpi_monthly.pct_change(12) * 100).rename('US_Inflation_YoY')
    inflation_spread = (us_inflation_yoy - eu_cpi_monthly).rename('Inflation_Spread_YoY')

    # 2. SPREAD DE RENDEMENT
    us_ty10_monthly = df_raw['US_TY10'].resample('ME').mean()
    eu_ty10_monthly = df_raw['EU_TY10'].resample('ME').mean()
    yield_spread = (us_ty10_monthly - eu_ty10_monthly).rename('Yield_Spread_10Y')

    # 3. AUTRES INDICATEURS MACRO
    us_unemployment = df_raw['US_u'].resample('ME').last().rename('US_Unemployment')
    fed_rate = df_raw['fed_ir'].resample('ME').last().rename('Fed_Rate')


    # --- C. Assembler le DataFrame final (avec LAG) ---
    df_monthly = pd.concat([
        y_target, 
        inflation_spread.shift(1), 
        yield_spread.shift(1),     
        us_unemployment.shift(1),
        fed_rate.shift(1)
    ], axis=1)

    df_monthly = df_monthly.dropna()
    
    print(f"   -> Données mensuelles prêtes ({df_monthly.shape[0]} observations)")
    return df_monthly


# --- FONCTION 2 : PIPELINE DE MODÉLISATION COMPLET ---

def build_model_pipeline(df_raw: pd.DataFrame, model_filename: str = 'linear_model.pkl', p_value_threshold: float = 0.05):
    """
    Exécute le pipeline complet :
    1. Prépare les données mensuelles
    2. Teste la stationnarité (ADF) des features
    3. Stationnarise conditionnellement
    4. Sépare Train/Test
    5. Entraîne le Pipeline (Scaler + Régression)
    6. Évalue le R²
    7. Sauvegarde le modèle en .pkl
    """
    
    # 1. Préparer les données
    df_model_base = prepare_monthly_data(df_raw)
    
    target = 'r_t'
    features_base = df_model_base.drop(columns=target)
    y = df_model_base[target]

    # 2. Test ADF et stationnarisation conditionnelle (TA DEMANDE CLÉ)
    print("\n2. Exécution du test ADF sur les features...")
    df_features_stat = pd.DataFrame(index=features_base.index)
    
    for col in features_base.columns:
        result = adfuller(features_base[col].dropna())
        p_value = result[1]
        
        if p_value > p_value_threshold:
            # NON-STATIONNAIRE -> On différencie
            print(f"   -> '{col}' (p={p_value:.3f}) est non-stationnaire. Application de .diff(1).")
            df_features_stat[col + '_change'] = features_base[col].diff(1)
        else:
            # STATIONNAIRE -> On garde l'original
            print(f"   -> '{col}' (p={p_value:.3f}) est stationnaire. Utilisation de l'original.")
            df_features_stat[col] = features_base[col]
            
    # 3. Créer le DataFrame final de modélisation
    df_model_final = pd.concat([y, df_features_stat], axis=1).dropna()
    
    # Mettre à jour y et X après les .diff()
    y_final = df_model_final[target]
    X_final = df_model_final.drop(columns=target)
    features_final = X_final.columns.tolist() # Noms des features stationnaires
    print(f"   -> Features finales pour le modèle : {features_final}")

    # 4. Découpage temporel (80/20)
    split_point = int(len(df_model_final) * 0.8)
    
    X_train = X_final.iloc[:split_point]
    y_train = y_final.iloc[:split_point]
    X_test = X_final.iloc[split_point:]
    y_test = y_final.iloc[split_point:]
    
    print(f"\n3. Découpage Train/Test : {len(X_train)} Train, {len(X_test)} Test")

    # 5. Créer le Pipeline (StandardScaler + Régression)
    preprocessor = ColumnTransformer(
        transformers=[
            ('num', StandardScaler(), features_final)
        ],
        remainder='passthrough'
    )
    
    model_pipeline = Pipeline(steps=[
        ('preprocessor', preprocessor),
        ('regressor', LinearRegression())
    ])

    # 6. Entraîner le Pipeline
    print("4. Entraînement du modèle...")
    model_pipeline.fit(X_train, y_train)

    # 7. Évaluer sur le Test Set
    predictions = model_pipeline.predict(X_test)
    r2 = r2_score(y_test, predictions)
    print(f"\n--- 5. ÉVALUATION (Out-of-Sample) ---")
    print(f"Score R² : {r2:.4f}")

    # 8. Analyser les coefficients
    final_model = model_pipeline.named_steps['regressor']
    print("\nCoefficients standardisés (comparables) :")
    print(pd.Series(final_model.coef_, index=features_final))

# --- 9. SAUVEGARDE DU MODÈLE  ---
    
    # Trouver le répertoire où se trouve ce script .py
    SCRIPT_DIR = Path(__file__).parent
    # Créer le chemin complet de sauvegarde
    SAVE_PATH = SCRIPT_DIR / model_filename
    
    print(f"\n6. Sauvegarde du pipeline dans '{SAVE_PATH}'...")
    
    with open(SAVE_PATH, 'wb') as file:
        pickle.dump(model_pipeline, file)
    
    print("Pipeline de modélisation terminé avec succès.")
    return model_pipeline
    
    print("Pipeline de modélisation terminé avec succès.")
    return model_pipeline

# --- EXÉCUTION DU SCRIPT ---

if __name__ == "__main__":
    
    # 1. Charger tes données brutes (supposées être dans df_final)
    # RAPPEL : Tu dois avoir corrigé EU_TY10 pour que ce soit quotidien
    print("Chargement des données brutes (simulation)...")
    try:
        # Tente de charger un fichier d'exemple, sinon crée un faux
        df_final = pd.read_csv(r"C:\Users\RiL\Desktop\Prog\forexalt\data\processed\data_for_model.csv")
    except FileNotFoundError:
        print("Fichier de données non trouvé. Création d'un DataFrame de test.")
        # Simuler les données brutes
        dates = pd.date_range('2014-01-01', '2025-10-31', freq='B') # Jours ouvrés
        n = len(dates)
        df_final = pd.DataFrame(
            {
                'EURUSD': 1.1 + np.random.randn(n).cumsum() * 0.001,
                'fed_ir': (np.sin(np.linspace(0, 5, n)) * 2 + 2.5).clip(0.1, 5.0),
                'US_CPI': (1.0 + np.sin(np.linspace(0, 10, n)) * 0.1 + np.linspace(0, 0.5, n)) * 230,
                'US_TY10': (np.cos(np.linspace(0, 10, n)) * 1.5 + 2.5) + np.random.rand(n) * 0.1,
                'US_u': (np.cos(np.linspace(0, 5, n)) * 2 + 5.5).clip(3.5, 9.0),
                'EU_CPI': (np.sin(np.linspace(0, 10, n)) * 1.5 + 2.0).clip(0, 4.0),
                'EU_TY10': (np.cos(np.linspace(0, 10, n)) * 1.0 + 1.5) + np.random.rand(n) * 0.1,
            }, index=dates
        )
        # Simuler les données mensuelles ffill
        df_final['fed_ir'] = df_final['fed_ir'].resample('M').ffill().ffill()
        df_final['US_CPI'] = df_final['US_CPI'].resample('M').ffill().ffill()
        df_final['US_u'] = df_final['US_u'].resample('M').ffill().ffill()
        df_final['EU_CPI'] = df_final['EU_CPI'].resample('M').ffill().ffill()
        df_final.index.name = 'date'

    # 2. Exécuter le pipeline complet
    build_model_pipeline(df_final, model_filename='linear_model.pkl')