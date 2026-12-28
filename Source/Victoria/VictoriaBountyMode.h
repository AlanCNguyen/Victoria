#pragma once

#include "CoreMinimal.h"
#include "GameFramework/GameModeBase.h"
#include "VictoriaBountyMode.generated.h"

class AVictoriaNPC;

UCLASS()
class VICTORIA_API AVictoriaBountyMode : public AGameModeBase
{
	GENERATED_BODY()
public:
	AVictoriaBountyMode();
	virtual void InitGame(const FString& MapName, const FString& Options, FString& ErrorMessage) override;
	virtual void StartPlay() override;
	virtual void Tick(float DeltaSeconds) override;
	FString Objective() const;
	FString Prompt() const;
	FVector Handoff() const;
	float CuffProgress = 0;
	bool IsEscorting() const;
	bool HasWarrant() const { return Target != nullptr; }
	bool IsOver() const { return !Result.IsEmpty(); }
	bool bCaptured = false;
	FString Result;
	UPROPERTY(VisibleInstanceOnly) TObjectPtr<AVictoriaNPC> Focus;

private:
	UPROPERTY() TArray<TObjectPtr<AVictoriaNPC>> Residents;
	UPROPERTY() TObjectPtr<AVictoriaNPC> Target;
	float Cooldown = 0;
	bool bClose = false;
	bool bCuffing = false;
	bool bCommandHeld = false;
	bool DetectShot(const APawn* Pawn);
	TWeakObjectPtr<AActor> LastWeapon;
	int32 LastAmmo = 0;
};
