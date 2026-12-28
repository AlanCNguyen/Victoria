#pragma once

#include "CoreMinimal.h"
#include "Engine/DataAsset.h"
#include "VictoriaNPCSettings.generated.h"

class UVictoriaMovementSettings;
class USoundBase;
class UAnimSequence;

// DA_NPCBehavior. Emotion vectors are (trust, fear, anger), in points.
UCLASS()
class VICTORIA_API UVictoriaNPCSettings : public UPrimaryDataAsset
{
	GENERATED_BODY()
public:
	UPROPERTY(EditAnywhere, Category="Scene") TObjectPtr<UVictoriaMovementSettings> Movement;
	UPROPERTY(EditAnywhere, Category="Scene") TMap<FName,TObjectPtr<UAnimSequence>> Animations;
	UPROPERTY(EditAnywhere, Category="Scene") TMap<FName,TObjectPtr<USoundBase>> Voices;
	UPROPERTY(EditAnywhere, Category="Scene") FVector Handoff = FVector(332,773,92);
	UPROPERTY(EditAnywhere, Category="Scene") FVector SafePoint = FVector(275,787,92);
	UPROPERTY(EditAnywhere, Category="Scene") FVector Retreat = FVector(100,151,92);
	UPROPERTY(EditAnywhere, Category="Scene") float HandoffRadius = 115;
	UPROPERTY(EditAnywhere, Category="Scene") float FollowDistance = 100;
	UPROPERTY(EditAnywhere, Category="Scene") float CuffSeconds = 1.8f;
	UPROPERTY(EditAnywhere, Category="Scene") float CommandDelay = .65f;
	UPROPERTY(EditAnywhere, Category="Scene") float KneelSeconds = .85f;
	UPROPERTY(EditAnywhere, Category="Scene") float TargetTolerance = 47;
	UPROPERTY(EditAnywhere, Category="Scene") float AttackWarning = .85f;
	UPROPERTY(EditAnywhere, Category="Scene") float StrikeRange = 122;
	UPROPERTY(EditAnywhere, Category="Scene") float StrikeInterval = 1.4f;
	UPROPERTY(EditAnywhere, Category="Scene") float StrikeDamage = 18;
	UPROPERTY(EditAnywhere, Category="Scene") float FleeSeconds = 3;
	UPROPERTY(EditAnywhere, Category="Scene") float RepathSeconds = .35f;

	UPROPERTY(EditAnywhere, Category="Behavior") FVector SuspectBaseline = FVector(55,21,12);
	UPROPERTY(EditAnywhere, Category="Behavior") FVector ResidentBaseline = FVector(63,27,6);
	UPROPERTY(EditAnywhere, Category="Behavior") FVector SuspectWeights = FVector(.8,1,1.2);
	UPROPERTY(EditAnywhere, Category="Behavior") float SuspectResolve = 45;
	UPROPERTY(EditAnywhere, Category="Behavior") float ResidentResolve = 38;
	UPROPERTY(EditAnywhere, Category="Behavior") float FearWeight = .6f;
	UPROPERTY(EditAnywhere, Category="Behavior") float AngerWeight = .9f;
	UPROPERTY(EditAnywhere, Category="Behavior") float ProximityBonus = 10;
	UPROPERTY(EditAnywhere, Category="Behavior") float RepeatPenalty = 4;
	UPROPERTY(EditAnywhere, Category="Behavior") float High = 60;
	UPROPERTY(EditAnywhere, Category="Behavior") float Shutdown = 85;
	UPROPERTY(EditAnywhere, Category="Behavior") float PointBlank = 100;
	UPROPERTY(EditAnywhere, Category="Behavior") float RecoveryDelay = 3;
	UPROPERTY(EditAnywhere, Category="Behavior") FVector RecoveryPerSecond = FVector(.5,4,.35);
	UPROPERTY(EditAnywhere, Category="Behavior") FVector Spoken = FVector(4,0,0);
	UPROPERTY(EditAnywhere, Category="Behavior") FVector Shouted = FVector(-3,12,6);
	UPROPERTY(EditAnywhere, Category="Behavior") FVector Aim = FVector(-6,16,10);
	UPROPERTY(EditAnywhere, Category="Behavior") FVector Lower = FVector(6,-12,0);
	UPROPERTY(EditAnywhere, Category="Behavior") FVector Shot = FVector(-10,35,25);
	UPROPERTY(EditAnywhere, Category="Behavior") FVector Injury = FVector(-20,45,55);
	UPROPERTY(EditAnywhere, Category="Behavior") FVector Crowded = FVector(-5,10,10);
	UPROPERTY(EditAnywhere, Category="Behavior") FVector Peaceful = FVector(2,-7,-3);
	UPROPERTY(EditAnywhere, Category="Behavior") FVector Honored = FVector(6,0,-5);
	UPROPERTY(EditAnywhere, Category="Behavior") float CalmRelief = 13;
	UPROPERTY(EditAnywhere, Category="Behavior") TMap<FName,float> Modifiers;

	float Score(FVector Mood, bool bSuspect, FName Command, bool bNear, int32 Repeats) const
	{
		const FVector Weighted = bSuspect ? Mood * SuspectWeights : Mood;
		if (Weighted.Z >= FMath::Max(Weighted.X, Weighted.Y)) return 0.f;
		const double Base = Mood.X + Mood.Y * FearWeight - Mood.Z * AngerWeight;
		return FMath::Clamp(float(Base) + Modifiers.FindRef(Command) +
			(bNear ? ProximityBonus : 0.f) - RepeatPenalty * Repeats, 0.f, 100.f);
	}
};
