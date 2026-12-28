#pragma once

#include "CoreMinimal.h"
#include "VictoriaVehiclePawn.h"
#include "VictoriaSuspectPawn.generated.h"

/** AI-driven fleeing car. Drives the highway lanes until spun out or boxed in. */
UCLASS()
class VICTORIA_API AVictoriaSuspectPawn : public AVictoriaVehiclePawn
{
	GENERATED_BODY()

public:
	AVictoriaSuspectPawn(const FObjectInitializer& ObjectInitializer);

	virtual void Tick(float DeltaSeconds) override;
	virtual bool CanBeEntered() const override { return false; }

	void Flee(const AActor* Pursuer);
	void Surrender();
	bool IsDisabled() const { return StunRemaining > 0.0f; }

private:
	void Drive(float Throttle, float Brake, float Steering, bool bHandbrake);

	UPROPERTY(EditAnywhere, Category = "Suspect")
	float CruiseMph = 72.0f;

	UPROPERTY(Transient)
	TObjectPtr<const AActor> Threat;

	bool bFleeing = false;
	bool bSurrendered = false;
	float FleeTime = 0.0f;
	float StunRemaining = 0.0f;
	float StuckTime = 0.0f;
	float ReverseRemaining = 0.0f;
};
