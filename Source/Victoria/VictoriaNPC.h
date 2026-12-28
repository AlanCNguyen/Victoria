#pragma once

#include "CoreMinimal.h"
#include "Components/SkeletalMeshComponent.h"
#include "GameFramework/Character.h"
#include "VictoriaNPC.generated.h"

class UVictoriaHealthComponent;
class UVictoriaNPCSettings;
class UDecalComponent;

// The kit's character impact branch only damages its own BP_Enemy classes.
UCLASS()
class VICTORIA_API UVictoriaNPCMesh : public USkeletalMeshComponent
{
	GENERATED_BODY()
protected:
	virtual void OnChildAttached(USceneComponent* Child) override;
private:
	void ResolveKitImpact(TWeakObjectPtr<UDecalComponent> Impact, TWeakObjectPtr<AActor> Weapon, uint64 Frame);
};

UENUM()
enum class EEncounterState : uint8
{
	Watching, HandsUp, Kneeling, Cuffed, Clearing, Safe, Approaching, Holding,
	Defiant, Cowering, Fleeing, Warning, Attacking, Dead, Captured
};

UCLASS()
class VICTORIA_API AVictoriaNPC : public ACharacter
{
	GENERATED_BODY()
public:
	AVictoriaNPC(const FObjectInitializer& Initializer);
	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;

	UPROPERTY(EditAnywhere, Category="Encounter") bool bSuspect = false;
	UPROPERTY(EditAnywhere, Category="Encounter") TObjectPtr<UVictoriaNPCSettings> Settings;
	UPROPERTY(VisibleAnywhere, Category="Encounter") TObjectPtr<UVictoriaHealthComponent> Health;
	UPROPERTY(VisibleInstanceOnly, Category="Encounter") EEncounterState State = EEncounterState::Watching;
	UPROPERTY(VisibleInstanceOnly, Category="Encounter") FVector Mood = FVector::ZeroVector;

	bool Secured() const;
	bool Hostile() const;
	bool CanCuff() const;
	bool CanSee(const AActor* Subject) const;
	void Observe(bool bAimedAt, bool bShot, bool bNear);
	void Command(FName Order, bool bNear);
	void Transition(EEncounterState Next);
	void Speak(FName Line, bool bPlayer = false) const;
	FString Status() const;
	FName ContextOrder() const;
	bool bWaiting = false;
	uint64 LastKitDamageFrame = MAX_uint64;

private:
	UFUNCTION() void Injured(float Amount, AActor* Causer, AController* InstigatorController, FVector Point);
	void Stimulus(FVector Delta);
	void React();
	void Animate();
	void Navigate(FVector Goal, float StopAt);
	float StateTime = 0;
	float QuietTime = 0;
	float PeaceTime = 0;
	float NextMove = 0;
	float NextStrike = 0;
	int32 Refusals = 0;
	bool bAiming = false;
	bool bCrowding = false;
	FName LastOrder;
	FName Playing;
};
