#pragma once

#include "CoreMinimal.h"
#include "Animation/AnimInstance.h"
#include "Components/ActorComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/DataAsset.h"
#include "Kismet/BlueprintFunctionLibrary.h"
#include "VictoriaDoorInteraction.generated.h"

UENUM(BlueprintType)
enum class EVictoriaDoorHandleType : uint8
{
	Automatic,
	Lever,
	RoundKnob,
	PullBar,
	PushOnly
};

/** The optional hardware mesh rotates around this component's local X spindle. */
UCLASS(ClassGroup=(Victoria), meta=(BlueprintSpawnableComponent))
class VICTORIA_API UVictoriaDoorHandleComponent : public UStaticMeshComponent
{
	GENERATED_BODY()
public:
	UVictoriaDoorHandleComponent();
	virtual void BeginPlay() override;
	int32 FindHinge(const FVector& Point) const;
	void BreakHinge(int32 Index, const FVector& Direction);

	static constexpr int32 HingeCount = 3;
	static inline const FName HingeTag = TEXT("VictoriaHinge");

	/** Automatic uses registered apartment hardware, otherwise a lever. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Door")
	EVictoriaDoorHandleType HandleType = EVictoriaDoorHandleType::Automatic;

	/** Signed angle about the spindle. Zero uses the handle type's default travel. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Door", meta=(ClampMin="-90", ClampMax="90"))
	float TurnDegrees = 0.f;

private:
	TWeakObjectPtr<UStaticMeshComponent> Plates[HingeCount];
};

USTRUCT(BlueprintType)
struct FVictoriaDoorParts
{
	GENERATED_BODY()

	UPROPERTY(EditAnywhere)
	TObjectPtr<UStaticMesh> Source;

	UPROPERTY(EditAnywhere)
	TObjectPtr<UStaticMesh> Leaf;

	UPROPERTY(EditAnywhere)
	TObjectPtr<UStaticMesh> Lever;

	// Leaf-local spindle and lever-local grip on the positive X face.
	UPROPERTY(EditAnywhere)
	FVector Pivot = FVector::ZeroVector;

	UPROPERTY(EditAnywhere)
	FVector Grip = FVector::ZeroVector;
};

UCLASS()
class VICTORIA_API UVictoriaDoorHardware : public UDataAsset
{
	GENERATED_BODY()
public:
	UPROPERTY(EditAnywhere)
	TArray<FVictoriaDoorParts> Parts;
};

UCLASS()
class VICTORIA_API UVictoriaDoorAnimInstance : public UAnimInstance
{
	GENERATED_BODY()
public:
	void BeginGrip(UStaticMeshComponent* Leaf, UVictoriaDoorHandleComponent* Pivot, UAnimMontage* Motion);
	void BeginPush(UStaticMeshComponent* Door, UAnimSequence* Clip, double Side);
	bool IsPushing() const { return bPushing; }
	bool HasContact(const UStaticMeshComponent* Door) const;
	virtual void NativePostEvaluateAnimation() override;
	virtual void NativeUninitializeAnimation() override;

private:
	void ReleaseGrip();
	bool AlignHand(const FVector& Target, double Weight);
	void SetSurfaceTarget(UStaticMeshComponent* Door, const APawn* Player, double Side);
	TWeakObjectPtr<UStaticMeshComponent> Handle;
	TWeakObjectPtr<UStaticMeshComponent> ActiveDoor;
	TWeakObjectPtr<UAnimMontage> GripMontage;
	FVector LocalGrip = FVector::ZeroVector;
	FQuat RestRotation = FQuat::Identity;
	TOptional<FQuat> WristInGrip;
	double Travel = 0.;
	bool bPushing = false;
};

UCLASS()
class VICTORIA_API UVictoriaDoorMotion : public UActorComponent
{
	GENERATED_BODY()
public:
	UVictoriaDoorMotion();
	void Start(UStaticMeshComponent* Door, USceneComponent* Pivot, float Limit, bool bOpening, UAnimSequence* Push);
	virtual void TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* TickFunction) override;

private:
	TWeakObjectPtr<UStaticMeshComponent> Leaf;
	TWeakObjectPtr<USceneComponent> Hinge;
	TWeakObjectPtr<UAnimSequence> PushClip;
	double Direction = 1.;
	double MaxAngle = 0.;
	double StartAngle = 0.;
	double Elapsed = 0.;
	bool bClosing = false;
	bool bPressing = false;
};

UCLASS()
class VICTORIA_API UVictoriaDoorLibrary : public UBlueprintFunctionLibrary
{
	GENERATED_BODY()
public:
	UFUNCTION(BlueprintCallable, Category="Door")
	static void ConfigureDoor(UStaticMeshComponent* Leaf, UVictoriaDoorHandleComponent* HandlePivot,
		USceneComponent* Handle, USceneComponent* PushSurface, const UVictoriaDoorHardware* Hardware);

	UFUNCTION(BlueprintPure, Category="Door")
	static bool CanReachDoor(UAnimInstance* Arms, UStaticMeshComponent* Leaf);

	UFUNCTION(BlueprintPure, Category="Door")
	static bool HasDoorContact(UAnimInstance* Arms, UStaticMeshComponent* Leaf);

	UFUNCTION(BlueprintPure, Category="Door")
	static UAnimSequence* DoorClip(UVictoriaDoorHandleComponent* HandlePivot, UAnimSequence* DefaultClip,
		UAnimSequence* PalmClip, UAnimSequence* BarClip, UAnimSequence* KnobClip, bool bClosing);

	UFUNCTION(BlueprintCallable, Category="Door")
	static void BeginDoorGrip(UAnimInstance* Arms, UStaticMeshComponent* Leaf, UAnimMontage* Motion,
		const UVictoriaDoorHardware* Hardware);

	static UVictoriaDoorHandleComponent* PrepareLeaf(UStaticMeshComponent* Leaf, const UVictoriaDoorHardware* Hardware);

	UFUNCTION(BlueprintPure, Category="Door")
	static bool ShouldPullDoor(UStaticMeshComponent* Leaf, USceneComponent* Hinge, float OpenAngle, bool bClosing);

	UFUNCTION(BlueprintPure, Category="Door")
	static bool CanUseDoor(UAnimInstance* Arms);

	UFUNCTION(BlueprintCallable, Category="Door")
	static void SwingDoor(UStaticMeshComponent* Leaf, USceneComponent* Hinge, float OpenAngle, bool bOpening,
		UAnimSequence* Push);
};
