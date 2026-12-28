#pragma once

#include "CoreMinimal.h"
#include "GameFramework/GameModeBase.h"
#include "VictoriaGameMode.generated.h"

class AVictoriaSuspectPawn;
class AVictoriaVehiclePawn;

UENUM(BlueprintType)
enum class EVictoriaPursuit : uint8
{
	// Waiting for the trooper to get in the cruiser.
	Staging,
	// Suspect is waiting ahead; lights and siren start the chase.
	Ready,
	Active,
	Stopped,
	Escaped
};

/** Sets up the highway stop and runs the pursuit: start, takedown, escape and retry. */
UCLASS()
class VICTORIA_API AVictoriaGameMode : public AGameModeBase
{
	GENERATED_BODY()

public:
	AVictoriaGameMode();

	virtual void StartPlay() override;
	virtual void Tick(float DeltaSeconds) override;
	virtual void RestartPlayer(AController* NewPlayer) override;

	EVictoriaPursuit GetPursuitState() const { return State; }
	UFUNCTION(BlueprintPure, Category = "Pursuit")
	bool IsPursuitOver() const { return State == EVictoriaPursuit::Stopped || State == EVictoriaPursuit::Escaped; }
	float GetPursuitSeconds() const { return PursuitSeconds; }
	// Negative before the suspect exists.
	float GetSuspectDistanceMeters() const;
	// 0..1 while the takedown is being confirmed.
	float GetTakedownProgress() const;
	const AVictoriaSuspectPawn* GetSuspect() const { return Suspect; }

	UFUNCTION(BlueprintCallable, Category = "Pursuit")
	void Retry();

private:
	void EndPursuit(EVictoriaPursuit Result);

	UPROPERTY(Transient)
	TObjectPtr<AVictoriaVehiclePawn> Cruiser;

	UPROPERTY(Transient)
	TObjectPtr<AVictoriaSuspectPawn> Suspect;

	EVictoriaPursuit State = EVictoriaPursuit::Staging;
	float PursuitSeconds = 0.0f;
	float StoppedSeconds = 0.0f;
};
