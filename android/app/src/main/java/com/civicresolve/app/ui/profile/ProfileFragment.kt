package com.civicresolve.app.ui.profile

import android.app.AlertDialog
import android.content.Intent
import android.graphics.Outline
import android.os.Bundle
import android.text.InputType
import android.view.LayoutInflater
import android.view.View
import android.view.ViewGroup
import android.view.ViewOutlineProvider
import android.widget.EditText
import android.widget.LinearLayout
import androidx.activity.result.contract.ActivityResultContracts
import androidx.fragment.app.Fragment
import androidx.lifecycle.lifecycleScope
import coil.load
import com.civicresolve.app.data.model.ApiErrorParser
import com.civicresolve.app.data.model.ChangePasswordRequest
import com.civicresolve.app.data.model.DeviceTokenRequest
import com.civicresolve.app.data.model.ProfileUpdateRequest
import com.civicresolve.app.data.model.VerifyOtpRequest
import com.civicresolve.app.data.remote.ApiClient
import com.civicresolve.app.data.remote.WebSocketManager
import com.civicresolve.app.data.session.SessionManager
import com.civicresolve.app.databinding.FragmentProfileBinding
import com.civicresolve.app.ui.auth.LoginActivity
import com.civicresolve.app.ui.publicportal.PublicPortalActivity
import com.civicresolve.app.util.FileUploadHelper
import com.civicresolve.app.util.UiHelpers
import kotlinx.coroutines.launch

class ProfileFragment : Fragment() {

    private var _binding: FragmentProfileBinding? = null
    private val binding get() = _binding!!

    private val photoPicker = registerForActivityResult(ActivityResultContracts.GetContent()) { uri ->
        if (uri == null) return@registerForActivityResult
        viewLifecycleOwner.lifecycleScope.launch {
            val part = FileUploadHelper.uriToMultipartPart(requireContext(), uri, "profile_photo") ?: return@launch
            try {
                val res = ApiClient.getApi(requireContext()).updateProfilePhoto(part)
                if (res.isSuccessful && res.body() != null) {
                    SessionManager(requireContext()).updateUser(res.body()!!.user)
                    res.body()!!.user.photoUrl?.takeIf { it.isNotBlank() }?.let {
                        binding.ivProfilePhoto.imageTintList = null
                        binding.ivProfilePhoto.setPadding(0, 0, 0, 0)
                        binding.ivProfilePhoto.load(it)
                    }
                    UiHelpers.toast(requireContext(), "Profile photo updated")
                } else {
                    UiHelpers.toast(requireContext(), "Photo upload failed")
                }
            } catch (e: Exception) {
                UiHelpers.toast(requireContext(), "Error: ${e.localizedMessage}")
            }
        }
    }

    override fun onCreateView(inflater: LayoutInflater, container: ViewGroup?, savedInstanceState: Bundle?): View {
        _binding = FragmentProfileBinding.inflate(inflater, container, false)
        return binding.root
    }

    override fun onViewCreated(view: View, savedInstanceState: Bundle?) {
        binding.ivProfilePhoto.outlineProvider = object : ViewOutlineProvider() {
            override fun getOutline(v: View, outline: Outline) {
                outline.setOval(0, 0, v.width, v.height)
            }
        }
        binding.ivProfilePhoto.clipToOutline = true

        loadProfile()

        binding.btnPickPhoto.setOnClickListener { photoPicker.launch("image/*") }
        binding.btnVerifyOtp.setOnClickListener { startOtpVerification() }
        binding.btnSaveProfile.setOnClickListener { saveProfile() }
        binding.btnChangePassword.setOnClickListener { openPasswordDialog() }

        val session = SessionManager(requireContext())
        binding.switchDarkMode.isChecked = session.getDarkMode() == 2
        binding.switchDarkMode.setOnCheckedChangeListener { btn, isChecked ->
            if (!btn.isPressed) return@setOnCheckedChangeListener
            session.setDarkMode(if (isChecked) 2 else 1)
            UiHelpers.applyUserPreferences(requireContext())
        }

        binding.switchTamilLang.isChecked = session.getLanguageCode() == "ta"
        binding.switchTamilLang.setOnCheckedChangeListener { btn, isChecked ->
            if (!btn.isPressed) return@setOnCheckedChangeListener
            session.setLanguageCode(if (isChecked) "ta" else "en")
            UiHelpers.applyUserPreferences(requireContext())
        }

        binding.btnPublicHelp.setOnClickListener {
            startActivity(Intent(requireContext(), PublicPortalActivity::class.java))
        }

        binding.btnLogout.setOnClickListener { logout() }
    }

    private fun logout() {
        val ctx = requireContext()
        val session = SessionManager(ctx)
        val fcmToken = session.getFcmToken()
        WebSocketManager.disconnect()
        viewLifecycleOwner.lifecycleScope.launch {
            try {
                if (!fcmToken.isNullOrBlank()) {
                    ApiClient.getApi(ctx).unregisterDeviceToken(DeviceTokenRequest(fcmToken))
                }
            } catch (_: Exception) {}
            session.clear()
            startActivity(
                Intent(ctx, LoginActivity::class.java).apply {
                    flags = Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_CLEAR_TASK
                }
            )
        }
    }

    private fun startOtpVerification() {
        val ctx = requireContext()
        viewLifecycleOwner.lifecycleScope.launch {
            try {
                val res = ApiClient.getApi(ctx).requestOtp()
                if (res.isSuccessful) {
                    val input = EditText(ctx).apply { hint = "Enter 6-digit OTP" }
                    AlertDialog.Builder(ctx)
                        .setTitle("Verify Account Email")
                        .setMessage("Enter the verification code dispatched to your registered email.")
                        .setView(input)
                        .setPositiveButton("Verify") { _, _ ->
                            viewLifecycleOwner.lifecycleScope.launch {
                                val ver = ApiClient.getApi(ctx).verifyOtp(VerifyOtpRequest(input.text.toString().trim()))
                                if (ver.isSuccessful && ver.body() != null) {
                                    SessionManager(ctx).updateUser(ver.body()!!.user)
                                    binding.tvVerifyStatus.text = "Verified Account ✓"
                                    UiHelpers.toast(ctx, "Account verified!")
                                } else {
                                    UiHelpers.toast(ctx, ApiErrorParser.parse(ver.errorBody()?.string(), "Invalid OTP"))
                                }
                            }
                        }
                        .setNegativeButton("Cancel", null)
                        .show()
                } else {
                    UiHelpers.toast(ctx, ApiErrorParser.parse(res.errorBody()?.string(), "OTP failed"))
                }
            } catch (e: Exception) {
                UiHelpers.toast(ctx, "Error: ${e.localizedMessage}")
            }
        }
    }

    private fun loadProfile() {
        val session = SessionManager(requireContext())
        binding.tvProfileHeader.text = session.getUsername()
        binding.tvRoleBadge.text = buildString {
            append("Role: ${session.getRoleDisplay()}")
            if (session.getDepartmentName().isNotBlank()) append(" • ${session.getDepartmentName()}")
        }
        binding.etEmail.setText(session.getEmail())
        binding.etPhone.setText(session.getPhone())

        viewLifecycleOwner.lifecycleScope.launch {
            try {
                val res = ApiClient.getApi(requireContext()).getProfile()
                if (res.isSuccessful && res.body() != null && _binding != null) {
                    val u = res.body()!!
                    session.updateUser(u)
                    binding.etFirstName.setText(u.firstName ?: "")
                    binding.etLastName.setText(u.lastName ?: "")
                    binding.etEmail.setText(u.email ?: "")
                    binding.etPhone.setText(u.phone ?: "")
                    binding.etAddress.setText(u.addressLine ?: "")
                    binding.etDistrict.setText(u.district ?: "")
                    binding.etTaluk.setText(u.taluk ?: "")
                    binding.etVillage.setText(u.villageTown ?: "")
                    binding.etPincode.setText(u.pincode ?: "")
                    binding.tvVerifyStatus.text = if (u.isVerified) "Verified Account ✓" else "Verification Pending"
                    u.photoUrl?.takeIf { it.isNotBlank() }?.let {
                        binding.ivProfilePhoto.imageTintList = null
                        binding.ivProfilePhoto.setPadding(0, 0, 0, 0)
                        binding.ivProfilePhoto.load(it)
                    }
                }
            } catch (_: Exception) {}
        }
    }

    private fun saveProfile() {
        val first = binding.etFirstName.text?.toString()?.trim().orEmpty()
        val last = binding.etLastName.text?.toString()?.trim().orEmpty()
        val email = binding.etEmail.text?.toString()?.trim().orEmpty()
        val phone = binding.etPhone.text?.toString()?.trim().orEmpty()

        viewLifecycleOwner.lifecycleScope.launch {
            try {
                val res = ApiClient.getApi(requireContext()).updateProfile(
                    ProfileUpdateRequest(
                        firstName = first,
                        lastName = last,
                        email = email,
                        phone = phone,
                        addressLine = binding.etAddress.text?.toString()?.trim().orEmpty(),
                        district = binding.etDistrict.text?.toString()?.trim().orEmpty(),
                        taluk = binding.etTaluk.text?.toString()?.trim().orEmpty(),
                        villageTown = binding.etVillage.text?.toString()?.trim().orEmpty(),
                        pincode = binding.etPincode.text?.toString()?.trim().orEmpty(),
                        preferredLanguage = SessionManager(requireContext()).getLanguageCode()
                    )
                )
                if (res.isSuccessful && res.body() != null) {
                    SessionManager(requireContext()).updateUser(res.body()!!.user)
                    UiHelpers.toast(requireContext(), "Profile updated")
                } else {
                    UiHelpers.toast(
                        requireContext(),
                        ApiErrorParser.parse(res.errorBody()?.string(), "Failed to update profile")
                    )
                }
            } catch (e: Exception) {
                UiHelpers.toast(requireContext(), "Offline or network error: ${e.localizedMessage}")
            }
        }
    }

    private fun openPasswordDialog() {
        val ctx = requireContext()
        val container = LinearLayout(ctx).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(48, 24, 48, 8)
        }
        val pwInputType = InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_VARIATION_PASSWORD
        val etOld = EditText(ctx).apply { hint = "Current Password"; inputType = pwInputType }
        val etNew = EditText(ctx).apply { hint = "New Password"; inputType = pwInputType }
        val etConfirm = EditText(ctx).apply { hint = "Confirm New Password"; inputType = pwInputType }
        container.addView(etOld)
        container.addView(etNew)
        container.addView(etConfirm)

        AlertDialog.Builder(ctx)
            .setTitle("Change Password")
            .setView(container)
            .setPositiveButton("Update") { _, _ ->
                viewLifecycleOwner.lifecycleScope.launch {
                    val res = ApiClient.getApi(ctx).changePassword(
                        ChangePasswordRequest(
                            etOld.text.toString(),
                            etNew.text.toString(),
                            etConfirm.text.toString()
                        )
                    )
                    if (res.isSuccessful) {
                        UiHelpers.toast(ctx, "Password updated successfully")
                    } else {
                        UiHelpers.toast(ctx, ApiErrorParser.parse(res.errorBody()?.string(), "Failed"))
                    }
                }
            }
            .setNegativeButton("Cancel", null)
            .show()
    }

    override fun onDestroyView() {
        super.onDestroyView()
        _binding = null
    }
}
