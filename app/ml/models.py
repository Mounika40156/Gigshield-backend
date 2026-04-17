"""
Machine Learning models for GigShield.

Three models, each built with scikit-learn:
  1. RiskAssessmentModel  - Gradient Boosted Trees for risk tier classification
  2. PremiumPricingModel  - Linear regression for premium calculation
  3. FraudDetectionModel  - Random Forest for fraud binary classification

Models are trained on synthetic data at startup (no external dataset needed).
In production these would be trained offline and loaded from disk.
"""

import numpy as np
from sklearn.ensemble import GradientBoostingClassifier, RandomForestClassifier
from sklearn.linear_model import LinearRegression
from sklearn.preprocessing import LabelEncoder

from app.data.mock_data import (
    CITY_RISK,
    PLATFORM_RISK_FACTORS,
    HISTORICAL_DISRUPTIONS,
)


# ---------------------------------------------------------------------------
# 1. Risk Assessment Model (XGBoost-style Gradient Boosted Trees)
#    Input:  city_risk_multiplier, platform_risk_factor, daily_earnings,
#            avg_disruptions, flood_risk
#    Output: risk zone (LOW=0, MEDIUM=1, HIGH=2)
# ---------------------------------------------------------------------------


class RiskAssessmentModel:
    """
    Classifies a worker into LOW / MEDIUM / HIGH risk zones based on
    city weather history, platform risk, earnings level, and flood exposure.
    Uses a Gradient Boosted Decision Tree (GBT) classifier.
    """

    def __init__(self):
        self.model = GradientBoostingClassifier(
            n_estimators=50, max_depth=3, random_state=42
        )
        self.label_encoder = LabelEncoder()
        self._train()

    def _train(self):
        """Generate synthetic training data from city/platform combinations and train."""
        X_train = []
        y_train = []

        cities = list(CITY_RISK.keys())
        platforms = list(PLATFORM_RISK_FACTORS.keys())

        for city in cities:
            city_data = CITY_RISK[city]
            avg_disruptions = np.mean(HISTORICAL_DISRUPTIONS.get(city, [2.0]))
            for platform in platforms:
                plat_factor = PLATFORM_RISK_FACTORS[platform]
                for earnings in [400, 600, 800, 1000, 1200]:
                    for noise in [-0.05, 0, 0.05]:
                        features = [
                            city_data["risk_multiplier"] + noise,
                            plat_factor,
                            earnings / 1000.0,  # normalise
                            avg_disruptions,
                            1.0 if city_data["flood_risk"] else 0.0,
                        ]
                        X_train.append(features)
                        y_train.append(city_data["zone"])

        X_train = np.array(X_train)
        y_train = self.label_encoder.fit_transform(y_train)
        self.model.fit(X_train, y_train)

    def predict(self, city: str, platform: str, daily_earnings: float) -> dict:
        """
        Returns risk profile dict:
          { zone: str, score: int, multiplier: float, flood_risk: bool }
        """
        city_data = CITY_RISK.get(city, CITY_RISK["Hyderabad"])
        plat_factor = PLATFORM_RISK_FACTORS.get(platform, 1.0)
        avg_disruptions = np.mean(HISTORICAL_DISRUPTIONS.get(city, [2.0]))

        features = np.array(
            [
                [
                    city_data["risk_multiplier"],
                    plat_factor,
                    daily_earnings / 1000.0,
                    avg_disruptions,
                    1.0 if city_data["flood_risk"] else 0.0,
                ]
            ]
        )

        zone_idx = self.model.predict(features)[0]
        zone_label = self.label_encoder.inverse_transform([zone_idx])[0]

        # Derive a numeric risk score (0-100)
        probabilities = self.model.predict_proba(features)[0]
        # Weighted score: higher probability of HIGH = higher score
        classes = list(self.label_encoder.classes_)
        high_idx = classes.index("HIGH") if "HIGH" in classes else 2
        medium_idx = classes.index("MEDIUM") if "MEDIUM" in classes else 1

        score = int(40 + probabilities[high_idx] * 45 + probabilities[medium_idx] * 15)
        score = max(20, min(score, 95))

        multiplier = round(city_data["risk_multiplier"] * plat_factor, 2)

        return {
            "zone": zone_label,
            "score": score,
            "multiplier": multiplier,
            "flood_risk": city_data["flood_risk"],
        }


# ---------------------------------------------------------------------------
# 2. Premium Pricing Model (Linear Regression)
#    Input:  base_price, risk_multiplier, platform_factor, avg_disruptions,
#            daily_earnings_normalised
#    Output: adjusted weekly premium
# ---------------------------------------------------------------------------


class PremiumPricingModel:
    """
    Adjusts the base plan price using a linear regression model trained
    on the relationship between risk factors and fair premium pricing.
    """

    def __init__(self):
        self.model = LinearRegression()
        self._train()

    def _train(self):
        """
        Synthetic training data: for each plan/city/platform combo,
        the target premium is base + adjustment proportional to risk.
        """
        X_train = []
        y_train = []

        base_prices = {"Basic": 49, "Standard": 99, "Premium": 149}

        for plan_name, base in base_prices.items():
            for city, cd in CITY_RISK.items():
                avg_d = np.mean(HISTORICAL_DISRUPTIONS.get(city, [2.0]))
                for platform, pf in PLATFORM_RISK_FACTORS.items():
                    for earnings in [500, 700, 900, 1100]:
                        risk_adj = (cd["risk_multiplier"] - 1.0) * 20
                        target = max(base - 5, min(base + risk_adj, base + 15))

                        features = [
                            base,
                            cd["risk_multiplier"],
                            pf,
                            avg_d,
                            earnings / 1000.0,
                        ]
                        X_train.append(features)
                        y_train.append(target)

        self.model.fit(np.array(X_train), np.array(y_train))

    def predict(
        self, plan: str, city: str, platform: str, daily_earnings: float
    ) -> int:
        """Return the AI-adjusted weekly premium as an integer."""
        base_prices = {"Basic": 49, "Standard": 99, "Premium": 149}
        base = base_prices.get(plan, 99)

        city_data = CITY_RISK.get(city, CITY_RISK["Hyderabad"])
        plat_factor = PLATFORM_RISK_FACTORS.get(platform, 1.0)
        avg_d = np.mean(HISTORICAL_DISRUPTIONS.get(city, [2.0]))

        features = np.array(
            [
                [
                    base,
                    city_data["risk_multiplier"],
                    plat_factor,
                    avg_d,
                    daily_earnings / 1000.0,
                ]
            ]
        )

        raw = self.model.predict(features)[0]
        # Clamp to sensible bounds: base-5 to base+15
        return int(max(base - 5, min(round(raw), base + 15)))


# ---------------------------------------------------------------------------
# 3. Fraud Detection Model (Random Forest Classifier)
#    Input:  trust_score, gps_match, login_active, claim_freq,
#            zone_density_flag
#    Output: 0 = APPROVE, 1 = REJECT
# ---------------------------------------------------------------------------


class FraudDetectionModel:
    """
    Binary classifier (APPROVE / REJECT) using a Random Forest.
    Features come from the worker's behavioural + device signals.
    """

    def __init__(self):
        self.model = RandomForestClassifier(
            n_estimators=100, max_depth=5, random_state=42
        )
        self._train()

    def _train(self):
        """
        Synthetic training data based on the fraud patterns described
        in the GigShield README (GPS spoof, ghost claims, ring attacks).

        Key insight: GPS mismatch + no platform login is a very strong
        fraud signal even with low claim frequency, because real workers
        always have GPS and platform activity.
        """
        np.random.seed(42)
        n_legit = 400
        n_fraud = 200

        # Legitimate workers: high trust, GPS ok, active logins
        legit_trust = np.random.randint(50, 100, n_legit)
        legit_gps = np.ones(n_legit)
        legit_login = np.ones(n_legit)
        legit_freq = np.random.uniform(0, 0.3, n_legit)
        legit_density = np.random.uniform(0, 0.2, n_legit)
        legit_labels = np.zeros(n_legit)

        # Fraud type 1: GPS spoof + no login (classic ring attack)
        n1 = 80
        f1_trust = np.random.randint(5, 45, n1)
        f1_gps = np.zeros(n1)
        f1_login = np.zeros(n1)
        f1_freq = np.random.uniform(0.1, 1.0, n1)
        f1_density = np.random.uniform(0.2, 1.0, n1)

        # Fraud type 2: GPS ok but no login (ghost claim)
        n2 = 60
        f2_trust = np.random.randint(10, 50, n2)
        f2_gps = np.ones(n2)
        f2_login = np.zeros(n2)
        f2_freq = np.random.uniform(0.2, 0.8, n2)
        f2_density = np.random.uniform(0.1, 0.6, n2)

        # Fraud type 3: Low trust with mixed signals
        n3 = 60
        f3_trust = np.random.randint(5, 35, n3)
        f3_gps = np.random.choice([0, 1], n3, p=[0.5, 0.5])
        f3_login = np.random.choice([0, 1], n3, p=[0.5, 0.5])
        f3_freq = np.random.uniform(0.3, 1.0, n3)
        f3_density = np.random.uniform(0.3, 1.0, n3)

        fraud_trust = np.concatenate([f1_trust, f2_trust, f3_trust])
        fraud_gps = np.concatenate([f1_gps, f2_gps, f3_gps])
        fraud_login = np.concatenate([f1_login, f2_login, f3_login])
        fraud_freq = np.concatenate([f1_freq, f2_freq, f3_freq])
        fraud_density = np.concatenate([f1_density, f2_density, f3_density])
        fraud_labels = np.ones(n1 + n2 + n3)

        X = np.column_stack(
            [
                np.concatenate([legit_trust, fraud_trust]),
                np.concatenate([legit_gps, fraud_gps]),
                np.concatenate([legit_login, fraud_login]),
                np.concatenate([legit_freq, fraud_freq]),
                np.concatenate([legit_density, fraud_density]),
            ]
        )
        y = np.concatenate([legit_labels, fraud_labels])

        indices = np.random.permutation(len(y))
        self.model.fit(X[indices], y[indices])

    def predict(
        self,
        trust_score: int,
        gps_active: bool,
        login_active: bool,
        claim_frequency: float = 0.1,
        zone_density: float = 0.1,
    ) -> dict:
        """
        Returns:
          { is_fraud: bool, confidence: float, prediction: str }
        """
        features = np.array(
            [
                [
                    trust_score,
                    1.0 if gps_active else 0.0,
                    1.0 if login_active else 0.0,
                    claim_frequency,
                    zone_density,
                ]
            ]
        )

        prediction = self.model.predict(features)[0]
        probabilities = self.model.predict_proba(features)[0]

        # Class 0 = legit, Class 1 = fraud
        fraud_prob = probabilities[1] if len(probabilities) > 1 else 0.0

        return {
            "is_fraud": bool(prediction == 1),
            "confidence": round(float(max(probabilities)), 3),
            "prediction": "REJECT" if prediction == 1 else "APPROVE",
        }


# ---------------------------------------------------------------------------
# Singleton instances — created once at import time
# ---------------------------------------------------------------------------

risk_model = RiskAssessmentModel()
premium_model = PremiumPricingModel()
fraud_model = FraudDetectionModel()
