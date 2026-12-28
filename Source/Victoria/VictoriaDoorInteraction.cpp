#include "VictoriaDoorInteraction.h"

#include "Animation/AnimMontage.h"
#include "Animation/AnimSequence.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshActor.h"
#include "Engine/World.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInterface.h"
#include "PhysicsEngine/BodySetup.h"
#include "TwoBoneIK.h"

namespace
{
	using EHandle = EVictoriaDoorHandleType;
	constexpr double ContactRadius = 4.;
	constexpr double ShoulderTravel = 14.;

	FVector LeafCenter(const UStaticMeshComponent* Leaf)
	{
		return Leaf->GetComponentTransform().TransformPosition(Leaf->GetStaticMesh()->GetBounds().Origin);
	}

	double SpanSign(const UStaticMeshComponent* Leaf, const USceneComponent* Hinge)
	{
		return Hinge && (LeafCenter(Leaf) - Hinge->GetComponentLocation()).Dot(Leaf->GetRightVector()) < 0. ? -1. : 1.;
	}

	double PlayerSide(UStaticMeshComponent* Leaf)
	{
		const APawn* Player = UGameplayStatics::GetPlayerPawn(Leaf, 0);
		if (!Player || !Leaf->GetStaticMesh()) return 1.;
		return (Player->GetActorLocation() - LeafCenter(Leaf)).Dot(Leaf->GetForwardVector());
	}

	const FVictoriaDoorParts* FindParts(UStaticMeshComponent* Leaf, const UVictoriaDoorHardware* Hardware)
	{
		if (!Hardware) return nullptr;
		return Hardware->Parts.FindByPredicate([Leaf](const FVictoriaDoorParts& Parts)
		{
			return Parts.Source && Parts.Leaf && Parts.Lever &&
				(Parts.Source == Leaf->GetStaticMesh() || Parts.Leaf == Leaf->GetStaticMesh());
		});
	}

	// Markers describe the +X face. Reflect across the slab, not the asset origin.
	FVector ContactPoint(UStaticMeshComponent* Leaf, bool bSurface, double Side)
	{
		const auto* Marker = FindObjectFast<USceneComponent>(Leaf->GetOwner(), bSurface ? TEXT("PushSurface") : TEXT("Handle"));
		const auto Bounds = Leaf->GetStaticMesh()->GetBounds();
		FVector Local = Marker ? Leaf->GetComponentTransform().InverseTransformPosition(Marker->GetComponentLocation()) : Bounds.Origin;
		if (Side < 0.) Local.X = 2. * Bounds.Origin.X - Local.X;
		return Leaf->GetComponentTransform().TransformPosition(Local);
	}
}

UVictoriaDoorHandleComponent::UVictoriaDoorHandleComponent()
{
	SetMobility(EComponentMobility::Movable);
	SetCollisionEnabled(ECollisionEnabled::NoCollision);
	SetCanEverAffectNavigation(false);
}

void UVictoriaDoorHandleComponent::BeginPlay()
{
	Super::BeginPlay();
	auto* Leaf = FindObjectFast<UStaticMeshComponent>(GetOwner(), TEXT("DoorMesh"));
	if (!Leaf || !Leaf->GetStaticMesh() || !Leaf->GetAttachParent()) return;
	auto* Hinge = Leaf->GetAttachParent();
	auto* Frame = Hinge->GetAttachParent();
	if (!Frame) return;
	// The original privacy meshes have decorative pins baked into both faces.
	// Use the stripped assembly even before the first interaction or shot.
	UVictoriaDoorLibrary::PrepareLeaf(Leaf, LoadObject<UVictoriaDoorHardware>(nullptr,
		TEXT("/Game/Apartment/Hardware/DA_DoorHardware.DA_DoorHardware")));
	auto* PlateMesh = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cube.Cube"));
	auto* PinMesh = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cylinder.Cylinder"));
	auto* Nickel = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Apartment/M_Apt_Nickel.M_Apt_Nickel"));
	if (!PlateMesh || !PinMesh || !Nickel) return;

	// Capture the closed pose by value: moving the parent also moves the leaf.
	const auto Slab = Leaf->GetStaticMesh()->GetBounds();
	const FTransform Transform = Leaf->GetComponentTransform();
	FVector Pivot = Transform.InverseTransformPosition(Hinge->GetComponentLocation());
	const double Inward = SpanSign(Leaf, Hinge);
	const FVector Scale = Transform.GetScale3D().GetAbs();
	if (Scale.GetMin() < UE_SMALL_NUMBER) return;
	double Depth = Slab.Origin.X;
	double Thickness = FMath::Min(2. * Slab.BoxExtent.X, 5.);
	if (const auto* Body = Leaf->GetStaticMesh()->GetBodySetup(); Body && Body->AggGeom.BoxElems.Num() == 1)
	{
		const auto& Box = Body->AggGeom.BoxElems[0];
		Depth = Box.Center.X;
		Thickness = Box.X;
	}
	// BP_Door's default placement includes the handle in its depth offset.
	// Rotate about the slab seam instead, without shifting the closed door.
	if (!Leaf->DoesSocketExist(TEXT("Hinge")))
	{
		Pivot.X = Depth;
		Hinge->SetWorldLocation(Transform.TransformPosition(Pivot));
		Leaf->SetWorldLocation(Transform.GetLocation());
	}
	auto Mount = [&](UStaticMesh* Mesh, USceneComponent* Parent, FVector Local, FVector Size)
	{
		auto* Part = NewObject<UStaticMeshComponent>(GetOwner(), NAME_None, RF_Transient);
		Part->SetupAttachment(Parent);
		Part->SetMobility(EComponentMobility::Movable);
		Part->SetStaticMesh(Mesh);
		Part->SetMaterial(0, Nickel);
		Part->ComponentTags.Add(HingeTag);
		Part->SetCanEverAffectNavigation(false);
		Part->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
		Part->SetCollisionResponseToAllChannels(ECR_Ignore);
		Part->SetCollisionResponseToChannel(ECC_Camera, ECR_Block);
		Part->RegisterComponent();
		Part->SetWorldTransform(FTransform(Transform.GetRotation(), Transform.TransformPosition(Local), Size / 100.));
		return Part;
	};
	for (int32 i = 0; i < HingeCount; ++i)
	{
		const double Z = Slab.Origin.Z + (i - 1) * Slab.BoxExtent.Z * .8;
		// Embed the back of the plate in the jamb. The pins remain exposed on
		// both sides of the opening, independent of the rotating Hinge component.
		const FVector Center(Pivot.X, Pivot.Y, Z);
		auto* Plate = Mount(PlateMesh, Frame, Center, FVector(Thickness * Scale.X + 1.6, 7., 10.));
		Plates[i] = Plate;
		// The strap's inner edge stays on the same axis as the jamb plate.
		const FVector StrapCenter = Center + FVector(0., Inward * 3.5 / Scale.Y, 0.);
		Mount(PlateMesh, Leaf, StrapCenter, FVector(Thickness * Scale.X + .8, 7., 6.));
		for (double Side : {-1., 1.})
			Mount(PinMesh, Plate, FVector(Pivot.X + Side * (Thickness * .5 + 1. / Scale.X), Pivot.Y + Inward * 2.5 / Scale.Y, Z),
				FVector(1.9, 1.9, 11.));
	}
}

int32 UVictoriaDoorHandleComponent::FindHinge(const FVector& Point) const
{
	for (int32 i = 0; i < HingeCount; ++i)
	{
		if (const auto* Plate = Plates[i].Get())
		{
			const FVector Offset = Point - Plate->GetComponentLocation();
			const double Height = Offset.Dot(Plate->GetUpVector());
			if (FMath::Abs(Height) <= 12. && Offset.SizeSquared() - Height * Height <= 8. * 8.) return i;
		}
	}
	return INDEX_NONE;
}

void UVictoriaDoorHandleComponent::BreakHinge(int32 Index, const FVector& Direction)
{
	auto* Plate = Plates[Index].Get();
	if (!Plate) return;
	auto* Graphite = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Apartment/M_Apt_Graphite.M_Apt_Graphite"));
	Plate->SetMaterial(0, Graphite);
	Plate->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	for (auto* Part : GetOwner()->GetComponentsByTag(UStaticMeshComponent::StaticClass(), HingeTag))
	{
		auto* Strap = CastChecked<UStaticMeshComponent>(Part);
		if (Strap->GetAttachParent() == GetAttachParent() && FindHinge(Strap->GetComponentLocation()) == Index)
		{
			Strap->SetMaterial(0, Graphite);
			Strap->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		}
	}
	for (USceneComponent* Child : Plate->GetAttachChildren())
	{
		auto* Pin = Cast<UStaticMeshComponent>(Child);
		if (!Pin || !Pin->ComponentHasTag(HingeTag)) continue;
		Pin->SetVisibility(false);
		Pin->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		const FVector Out = (Pin->GetComponentLocation() - Plate->GetComponentLocation()).GetSafeNormal();
		auto* Piece = GetWorld()->SpawnActor<AStaticMeshActor>(Pin->GetComponentLocation() + Out * 2., Pin->GetComponentRotation());
		if (!Piece) continue;
		Piece->SetLifeSpan(3.f);
		auto* Body = Piece->GetStaticMeshComponent();
		Body->SetMobility(EComponentMobility::Movable);
		Body->SetCanEverAffectNavigation(false);
		Body->SetStaticMesh(Pin->GetStaticMesh());
		Body->SetMaterial(0, Pin->GetMaterial(0));
		Body->SetWorldScale3D(Pin->GetComponentScale());
		Body->SetCollisionResponseToAllChannels(ECR_Ignore);
		Body->SetCollisionResponseToChannel(ECC_WorldStatic, ECR_Block);
		Body->SetCollisionEnabled(ECollisionEnabled::PhysicsOnly);
		Body->SetSimulatePhysics(true);
		Body->SetPhysicsLinearVelocity(Out * 140. + Direction * 55. + FVector(0, 0, 65));
		Body->SetPhysicsAngularVelocityInDegrees(Plate->GetRightVector() * 660.);
	}
}

void UVictoriaDoorLibrary::ConfigureDoor(UStaticMeshComponent* Leaf, UVictoriaDoorHandleComponent* HandlePivot,
	USceneComponent* Handle, USceneComponent* PushSurface, const UVictoriaDoorHardware* Hardware)
{
	if (!Leaf || !Leaf->GetStaticMesh() || !HandlePivot || !Handle || !PushSurface) return;
	if (Leaf->DoesSocketExist(TEXT("Hinge")))
	{
		const FVector Anchor = Leaf->GetSocketTransform(TEXT("Hinge"), RTS_Component).GetLocation();
		Leaf->SetRelativeLocation(-Leaf->GetRelativeTransform().TransformVector(Anchor));
	}
	if (HandlePivot->HandleType == EHandle::Automatic)
	{
		const auto Bounds = Leaf->GetStaticMesh()->GetBounds();
		const auto* Parts = FindParts(Leaf, Hardware);
		const double Sign = SpanSign(Leaf, Leaf->GetAttachParent());
		const double Height = FMath::Clamp(102. - Bounds.BoxExtent.Z, -Bounds.BoxExtent.Z, Bounds.BoxExtent.Z);
		const double Latch = FMath::Max(0., Bounds.BoxExtent.Y - 10.);
		HandlePivot->SetRelativeLocation(Parts ? Parts->Pivot : Bounds.Origin + FVector(0., Sign * Latch, Height));
		Handle->SetRelativeLocation(Parts ? Parts->Grip : FVector(Bounds.BoxExtent.X + 4., -Sign * 6., 0.));
		PushSurface->SetRelativeLocation(Bounds.Origin + FVector(Bounds.BoxExtent.X + 2., 0., Height + 35.));
	}
	// Sockets travel with a reusable asset. A missing socket leaves the editable marker alone.
	if (Leaf->DoesSocketExist(TEXT("HandlePivot")))
	{
		HandlePivot->SetRelativeTransform(Leaf->GetSocketTransform(TEXT("HandlePivot"), RTS_Component));
	}
	for (USceneComponent* Point : {Handle, PushSurface})
	{
		if (Leaf->DoesSocketExist(Point->GetFName()))
		{
			Point->SetWorldTransform(Leaf->GetSocketTransform(Point->GetFName()));
		}
	}
}

UAnimSequence* UVictoriaDoorLibrary::DoorClip(UVictoriaDoorHandleComponent* HandlePivot, UAnimSequence* DefaultClip,
	UAnimSequence* PalmClip, UAnimSequence* BarClip, UAnimSequence* KnobClip, bool bClosing)
{
	if (!HandlePivot) return DefaultClip;
	switch (HandlePivot->HandleType)
	{
	case EHandle::PushOnly: return PalmClip;
	case EHandle::PullBar: return BarClip;
	case EHandle::RoundKnob: return bClosing ? DefaultClip : KnobClip;
	default: return DefaultClip;
	}
}

bool UVictoriaDoorLibrary::ShouldPullDoor(UStaticMeshComponent* Leaf, USceneComponent* Hinge,
	float OpenAngle, bool bClosing)
{
	if (!Leaf || !Leaf->GetStaticMesh() || !Hinge) return false;
	const double Side = PlayerSide(Leaf) * SpanSign(Leaf, Hinge);
	return bClosing ? Side * Hinge->GetRelativeRotation().Yaw > 0. : Side * OpenAngle < 0.;
}

bool UVictoriaDoorLibrary::CanUseDoor(UAnimInstance* Arms)
{
	const auto* Instance = Cast<UVictoriaDoorAnimInstance>(Arms);
	return Arms && (!Arms->Montage_IsPlaying(nullptr) || (Instance && Instance->IsPushing()));
}

bool UVictoriaDoorLibrary::CanReachDoor(UAnimInstance* Arms, UStaticMeshComponent* Leaf)
{
	if (!CanUseDoor(Arms) || !Leaf || !Leaf->GetStaticMesh()) return false;
	const auto* Mesh = Arms->GetSkelMeshComponent();
	const auto* Pivot = Leaf->GetOwner()->FindComponentByClass<UVictoriaDoorHandleComponent>();
	if (!Mesh || !Pivot || !Mesh->DoesSocketExist(TEXT("hand_l"))) return false;
	const FVector Point = ContactPoint(Leaf, Pivot->HandleType == EHandle::PushOnly, PlayerSide(Leaf));
	const FVector A = Mesh->GetSocketLocation(TEXT("upperarm_l"));
	const FVector B = Mesh->GetSocketLocation(TEXT("lowerarm_l"));
	const FVector C = Mesh->GetSocketLocation(TEXT("hand_l"));
	// The kit's interaction trace is longer than an arm. Budget the same 14 cm
	// of shoulder travel as the IK solver, plus the wrist-to-palm distance.
	const double Reach = (B-A).Size() + (C-B).Size() + ShoulderTravel + 9.;
	return FVector::DistSquared(A, Point) <= FMath::Square(Reach);
}

bool UVictoriaDoorLibrary::HasDoorContact(UAnimInstance* Arms, UStaticMeshComponent* Leaf)
{
	const auto* Instance = Cast<UVictoriaDoorAnimInstance>(Arms);
	return Instance && Instance->HasContact(Leaf);
}

bool UVictoriaDoorAnimInstance::HasContact(const UStaticMeshComponent* Door) const
{
	const auto* Target = Handle.Get();
	const auto* Mesh = GetSkelMeshComponent();
	if (!Target || !Mesh || !Door || ActiveDoor.Get() != Door || !GripMontage.IsValid() ||
		!Montage_IsPlaying(GripMontage.Get())) return false;
	// Test the evaluated glove, not the requested IK position: a fully extended
	// arm or a step backwards during the reach must not release the latch.
	const FVector Palm = (Mesh->GetSocketLocation(TEXT("middle_02_l")) + Mesh->GetSocketLocation(TEXT("thumb_02_l"))) * .5;
	return FVector::DistSquared(Palm, Target->GetComponentTransform().TransformPosition(LocalGrip)) <= FMath::Square(ContactRadius);
}

void UVictoriaDoorLibrary::SwingDoor(UStaticMeshComponent* Leaf, USceneComponent* Hinge,
	float OpenAngle, bool bOpening, UAnimSequence* Push)
{
	if (!Leaf || !Hinge) return;
	auto* Owner = Leaf->GetOwner();
	auto* Motion = Owner->FindComponentByClass<UVictoriaDoorMotion>();
	if (!Motion)
	{
		Motion = NewObject<UVictoriaDoorMotion>(Owner, NAME_None, RF_Transient);
		Motion->RegisterComponent();
	}
	Motion->Start(Leaf, Hinge, OpenAngle, bOpening, Push);
}

UVictoriaDoorMotion::UVictoriaDoorMotion()
{
	PrimaryComponentTick.bCanEverTick = true;
	PrimaryComponentTick.bStartWithTickEnabled = false;
}

void UVictoriaDoorMotion::Start(UStaticMeshComponent* Door, USceneComponent* Pivot, float Limit, bool bOpening,
	UAnimSequence* Push)
{
	Leaf = Door;
	Hinge = Pivot;
	PushClip = Push;
	MaxAngle = FMath::Abs(Limit);
	StartAngle = Pivot->GetRelativeRotation().Yaw;
	// Component transform updates can leave a tiny residual yaw after closing.
	// Only a genuinely ajar leaf should retain its previous swing direction.
	if (FMath::IsNearlyZero(StartAngle, .01)) StartAngle = 0.;
	Direction = (StartAngle == 0. ? PlayerSide(Door) * SpanSign(Door, Pivot) : StartAngle) < 0. ? -1. : 1.;
	bClosing = !bOpening;
	bPressing = false;
	Elapsed = 0.;
	SetComponentTickEnabled(true);
}

void UVictoriaDoorMotion::TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* TickFunction)
{
	Super::TickComponent(DeltaTime, TickType, TickFunction);
	auto* Door = Leaf.Get();
	auto* Pivot = Hinge.Get();
	if (!Door || !Pivot || !Door->GetStaticMesh())
	{
		SetComponentTickEnabled(false);
		return;
	}

	const double Angle = Pivot->GetRelativeRotation().Yaw;
	const double Crack = FMath::Min(MaxAngle, 10.);
	double Next = Angle;
	ACharacter* Player = UGameplayStatics::GetPlayerCharacter(this, 0);
	if (bClosing || FMath::Abs(Angle) < Crack - .001)
	{
		const double Duration = bClosing ? FMath::Max(.22, FMath::Abs(StartAngle) / 115.) : .18;
		const double Progress = FMath::Min(1., (Elapsed + DeltaTime) / Duration);
		Next = FMath::Lerp(StartAngle, bClosing ? 0. : Direction * Crack, FMath::SmoothStep(0., 1., Progress));
		if (bClosing && Player)
		{
			// Pause the closing sweep if the player is in its path.
			const FVector Axis = Pivot->GetUpVector();
			const FVector Center = LeafCenter(Door) - Pivot->GetComponentLocation();
			const FVector Pos = Player->GetActorLocation() - Pivot->GetComponentLocation();
			const FVector Local = Pos.RotateAngleAxis(Angle - Next, Axis) - Center;
			const FVector Extent = Door->GetStaticMesh()->GetBounds().BoxExtent * Door->GetComponentScale().GetAbs();
			const auto* Capsule = Player->GetCapsuleComponent();
			const double Radius = Capsule->GetScaledCapsuleRadius();
			const double End = FMath::Max(0., FMath::Abs(Local.Dot(Door->GetRightVector())) - Extent.Y);
			const double Face = FMath::Max(0., FMath::Abs(Local.Dot(Door->GetForwardVector())) - 3.);
			if (FMath::Abs(Local.Dot(Axis)) < Extent.Z + Capsule->GetScaledCapsuleHalfHeight() &&
				End*End + Face*Face < Radius*Radius) return;
		}
		Elapsed += DeltaTime;
		if (Progress >= 1. && bClosing) SetComponentTickEnabled(false);
	}
	else if (Player)
	{
		const bool bWasPressing = bPressing;
		bPressing = false;
		const double Side = Direction * SpanSign(Door, Pivot);
		const FVector Normal = Side * Door->GetForwardVector();
		const FVector Offset = Player->GetActorLocation() - LeafCenter(Door);
		const double Gap = Offset.Dot(Normal);
		const auto* Capsule = Player->GetCapsuleComponent();
		if (Gap < 0. || Gap > Capsule->GetScaledCapsuleRadius() + 7.) return;
		const FVector Extent = Door->GetStaticMesh()->GetBounds().BoxExtent * Door->GetComponentScale().GetAbs();
		if (FMath::Abs(Offset.Dot(Door->GetRightVector())) > Extent.Y + 5. ||
			FMath::Abs(Offset.Dot(Door->GetUpVector())) > Extent.Z + Capsule->GetScaledCapsuleHalfHeight()) return;

		// Velocity drops to zero against collision. Use movement intent for pressure.
		const auto* Move = Player->GetCharacterMovement();
		const double Pressure = -Move->GetCurrentAcceleration().Dot(Normal) / FMath::Max(1.f, Move->GetMaxAcceleration());
		if (Pressure <= .05) return;
		auto* Main = Player->GetMesh()->GetAnimInstance();
		auto* Arms = Main ? Cast<UVictoriaDoorAnimInstance>(Main->GetLinkedAnimGraphInstanceByTag(TEXT("upperbody"))) : nullptr;
		if (Arms && !UVictoriaDoorLibrary::CanUseDoor(Arms)) return;
		bPressing = true;
		if (Arms && !bWasPressing && !Arms->IsPushing() && PushClip.IsValid())
		{
			Arms->BeginPush(Door, PushClip.Get(), Side);
		}
		const double Arm = FMath::Max(30., (Player->GetActorLocation() - Pivot->GetComponentLocation()).Size2D());
		const double Speed = FMath::Min(125., FMath::RadiansToDegrees(Move->GetMaxSpeed() * Pressure / Arm));
		Next = Direction * FMath::Min(MaxAngle, FMath::Abs(Angle) + Speed * DeltaTime);
		if (FMath::Abs(Next) >= MaxAngle) SetComponentTickEnabled(false);
	}
	Pivot->SetRelativeRotation(FRotator(0., Next, 0.));
}

void UVictoriaDoorLibrary::BeginDoorGrip(UAnimInstance* Arms, UStaticMeshComponent* Leaf,
	UAnimMontage* Motion, const UVictoriaDoorHardware* Hardware)
{
	auto* Instance = Cast<UVictoriaDoorAnimInstance>(Arms);
	if (!Instance || !Leaf || !Leaf->GetStaticMesh() || !Motion) return;
	if (auto* Pivot = PrepareLeaf(Leaf, Hardware))
		Instance->BeginGrip(Leaf, Pivot, Motion);
}

UVictoriaDoorHandleComponent* UVictoriaDoorLibrary::PrepareLeaf(UStaticMeshComponent* Leaf, const UVictoriaDoorHardware* Hardware)
{
	auto* Pivot = Leaf->GetOwner()->FindComponentByClass<UVictoriaDoorHandleComponent>();
	if (!Pivot) return nullptr;
	if (Pivot->HandleType == EHandle::Automatic && !Pivot->GetStaticMesh())
	{
		if (const auto* Parts = FindParts(Leaf, Hardware))
		{
			Leaf->SetStaticMesh(Parts->Leaf);
			Pivot->SetStaticMesh(Parts->Lever);
		}
	}
	return Pivot;
}

void UVictoriaDoorAnimInstance::BeginGrip(UStaticMeshComponent* Leaf, UVictoriaDoorHandleComponent* Pivot,
	UAnimMontage* Motion)
{
	ReleaseGrip();
	ActiveDoor = Leaf;
	const EHandle GripType = Pivot->HandleType;
	Handle = GripType == EHandle::PushOnly ? Leaf : Pivot;
	RestRotation = Handle->GetRelativeRotation().Quaternion();
	const double Side = PlayerSide(Leaf);
	const FVector Point = ContactPoint(Leaf, GripType == EHandle::PushOnly, Side);
	LocalGrip = Handle->GetComponentTransform().InverseTransformPosition(Point);
	GripMontage = Motion;
	if (GripType == EHandle::PullBar || GripType == EHandle::PushOnly) return;
	Travel = Pivot->TurnDegrees;
	if (FMath::IsNearlyZero(Travel))
	{
		// Choose the spindle direction that lowers the grip, including flipped pivots.
		const FVector Tangent = Pivot->GetForwardVector().Cross(Point - Pivot->GetComponentLocation());
		Travel = GripType == EHandle::RoundKnob ? 50. : (Tangent.Z > 0. ? -32. : 32.);
	}
}

void UVictoriaDoorAnimInstance::ReleaseGrip()
{
	if (auto* Lever = Handle.Get(); Lever && Travel != 0.) Lever->SetRelativeRotation(RestRotation);
	Travel = 0.;
	WristInGrip.Reset();
	bPushing = false;
	ActiveDoor.Reset();
	Handle.Reset();
	GripMontage.Reset();
}

void UVictoriaDoorAnimInstance::BeginPush(UStaticMeshComponent* Door, UAnimSequence* Clip, double Side)
{
	const APawn* Player = TryGetPawnOwner();
	if (!Player) return;
	auto* Motion = PlaySlotAnimationAsDynamicMontage(Clip, TEXT("DefaultSlot"), .08f, .12f, 1.35f);
	if (!Motion) return;
	ReleaseGrip();
	bPushing = true;
	Handle = Door;
	GripMontage = Motion;
	SetSurfaceTarget(Door, Player, Side);
}

void UVictoriaDoorAnimInstance::SetSurfaceTarget(UStaticMeshComponent* Door, const APawn* Player, double Side)
{
	const auto* Pivot = Door->GetOwner()->FindComponentByClass<UVictoriaDoorHandleComponent>();
	if (Door->DoesSocketExist(TEXT("PushSurface")) || (Pivot && Pivot->HandleType != EHandle::Automatic))
	{
		LocalGrip = Door->GetComponentTransform().InverseTransformPosition(ContactPoint(Door, true, Side));
		return;
	}
	// Plant above the hardware, at the player's point of contact, not the latch.
	FVector Contact = Player->GetActorLocation() + FVector(0, 0, 54);
	if (auto* PC = Cast<APlayerController>(Player->GetController()))
	{
		FVector Eye;
		FRotator Look;
		PC->GetPlayerViewPoint(Eye, Look);
		// Keep the brace just below the sight line even when crouching.
		Contact.Z = Eye.Z - 5. + FMath::Clamp(Look.Vector().Z * 20., -14., 3.);
	}
	LocalGrip = Door->GetComponentTransform().InverseTransformPosition(Contact);
	const auto Bounds = Door->GetStaticMesh()->GetBounds();
	const double Width = FMath::Max(0., Bounds.BoxExtent.Y - 10.);
	LocalGrip.Y = FMath::Clamp(LocalGrip.Y, Bounds.Origin.Y-Width, Bounds.Origin.Y+Width);
	LocalGrip.X = Bounds.Origin.X + Side * (Bounds.BoxExtent.X + 2.);
}

void UVictoriaDoorAnimInstance::NativeUninitializeAnimation()
{
	ReleaseGrip();
	Super::NativeUninitializeAnimation();
}

void UVictoriaDoorAnimInstance::NativePostEvaluateAnimation()
{
	Super::NativePostEvaluateAnimation();
	auto* Lever = Handle.Get();
	if (!Lever)
	{
		if (bPushing) ReleaseGrip();
		return;
	}
	auto* Motion = GripMontage.Get();
	if (!Motion || !Montage_IsPlaying(Motion))
	{
		ReleaseGrip();
		return;
	}
	// Closing grips the moving bar without depressing the latch a second time.
	if (Travel != 0.)
	{
		const double Turn = FMath::Clamp(GetCurveValue(TEXT("VictoriaDoorTurn")), 0.f, 1.f);
		const double Angle = FMath::DegreesToRadians(Travel * Turn);
		Lever->SetRelativeRotation(RestRotation * FQuat(FVector::ForwardVector, Angle));
	}
	const double Weight = FMath::Clamp(GetCurveValue(TEXT("VictoriaDoorGrip")), 0.f, 1.f);
	if (Weight > 0.)
	{
		const bool bTouching = AlignHand(Lever->GetComponentTransform().TransformPosition(LocalGrip), Weight);
		if (!bPushing && Weight >= .99 && !bTouching) ReleaseGrip();
	}
}

bool UVictoriaDoorAnimInstance::AlignHand(const FVector& Target, double Weight)
{
	// Post-evaluation sees the final procedural weapon pose, before the mesh
	// flips its component-space buffers and updates socket attachments.
	auto* Mesh = GetSkelMeshComponent();
	if (!Mesh || !Mesh->GetSkeletalMeshAsset()) return false;
	const FReferenceSkeleton& Skeleton = Mesh->GetSkeletalMeshAsset()->GetRefSkeleton();
	auto& Pose = Mesh->GetEditableComponentSpaceTransforms();
	const int32 Upper = Mesh->GetBoneIndex(TEXT("upperarm_l"));
	const int32 Lower = Mesh->GetBoneIndex(TEXT("lowerarm_l"));
	const int32 Hand = Mesh->GetBoneIndex(TEXT("hand_l"));
	const int32 Finger = Mesh->GetBoneIndex(TEXT("middle_02_l"));
	const int32 Thumb = Mesh->GetBoneIndex(TEXT("thumb_02_l"));
	if (!Pose.IsValidIndex(Upper) || !Pose.IsValidIndex(Lower) || !Pose.IsValidIndex(Hand) ||
		!Pose.IsValidIndex(Finger) || !Pose.IsValidIndex(Thumb)) return false;

	const FVector Palm = (Pose[Finger].GetLocation() + Pose[Thumb].GetLocation()) * .5;
	FTransform Shoulder = Pose[Upper], Elbow = Pose[Lower], Glove = Pose[Hand];
	const FVector A = Shoulder.GetLocation(), B = Elbow.GetLocation(), C = Glove.GetLocation();
	FQuat Twist = FQuat::Identity;
	if (Travel != 0.)
	{
		// Capture the animated grasp once. While planted, the wrist and hardware
		// share the same signed rotation regardless of the player's approach side.
		const FQuat Grip = Mesh->GetComponentQuat().Inverse() * Handle->GetComponentQuat();
		if (!WristInGrip.IsSet() && Weight >= .99)
		{
			WristInGrip = Grip.Inverse() * Glove.GetRotation();
		}
		if (WristInGrip.IsSet())
		{
			const FQuat Planted = Grip * WristInGrip.GetValue();
			Twist = FQuat::Slerp(Glove.GetRotation(), Planted, Weight) * Glove.GetRotation().Inverse();
		}
	}
	const FVector Wrist = FMath::Lerp(Palm, Mesh->GetComponentTransform().InverseTransformPosition(Target), Weight)
		- Twist.RotateVector(Palm-C);
	const double Reach = (B-A).Size() + (C-B).Size();
	// Allow a short shoulder reach, but never stretch the arm to the kit's
	// full interaction trace distance or move the player's camera/capsule.
	const FVector Lean = (Wrist-A).GetSafeNormal() * FMath::Clamp((Wrist-A).Size()-Reach+1., 0., ShoulderTravel*Weight);
	Shoulder.AddToTranslation(Lean);
	Elbow.AddToTranslation(Lean);
	Glove.AddToTranslation(Lean);
	const FVector Pole = B + Lean + (B - (A+C)*.5).GetSafeNormal() * 30.;
	AnimationCore::SolveTwoBoneIK(Shoulder, Elbow, Glove, Pole, Wrist, false, 1., 1.);
	Glove.SetRotation(Twist * Pose[Hand].GetRotation());

	// Carry fingers, twist bones and sleeve correctives with their segment.
	for (int32 Index = Pose.Num()-1; Index >= Upper; --Index)
	{
		int32 Parent = Index;
		while (Parent > Upper && Parent != Lower && Parent != Hand)
		{
			Parent = Skeleton.GetParentIndex(Parent);
		}
		if (Parent < Upper) continue;
		const FTransform& Solved = Parent == Hand ? Glove : Parent == Lower ? Elbow : Shoulder;
		Pose[Index] = Index == Parent ? Solved : Pose[Index].GetRelativeTransform(Pose[Parent]) * Solved;
	}
	const FVector SolvedPalm = (Pose[Finger].GetLocation() + Pose[Thumb].GetLocation()) * .5;
	return FVector::DistSquared(Mesh->GetComponentTransform().TransformPosition(SolvedPalm), Target)
		<= FMath::Square(ContactRadius);
}
